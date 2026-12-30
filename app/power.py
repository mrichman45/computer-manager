"""What the Legion does by itself for each power mode, on the charger and on battery. Runs inside computerctld.
It was the owner's own script legion-system (with legion-power) until 0.11.0; tests/old/ has them, to compare with.

  1. brings the RTX back when it's missing (Dynamic Graphics mode), at boot and after sleep
  2. matches CPU speed and fans to the Fn+Q mode:
       quiet        turbo off, QUIET_CAP,    the firmware's fans
       balanced     turbo on,  BALANCED_CAP, the firmware's fan curve
       performance  turbo on,  full speed,   the firmware's fan curve, the higher fan limit while hot (BOOST_ON/BOOST_OFF);
                    on the charger the CPU's long-term power is held at RED_PL1 or more
       custom       turbo on,  full speed,   fans as in performance; the limits come from tuning.py
     fan_unlock isn't just a higher limit: it's the firmware's extreme cooling, 5600 rpm even at 52 °C (measured 2026-12-23).
     The old script had it on all the time in custom; without it that mode runs at 1800 rpm when cool.
  3. tells power-profiles-daemon the same mode. Fn+Q changes platform_profile in the firmware and the daemon doesn't watch
     that; it owns the CPU's energy preference (EPP), so that's never written here
  4. runs nvidia-powerd only on the charger: on battery it would hold the RTX awake
  5. saves power on battery (tunables()), and undoes that on the charger
  6. RTX HDMI audio follows displays plugged into the RTX (a udev rule touches HDMI_FLAG)

While "Fans at full speed" is on (hw's fan-full file exists) the fans are left alone."""
import glob, os, subprocess, time
import automation, hw as hardware
from hw import ROOT, RUN, STATE, SYS, number, rd_safe

OFF = f"{STATE}/automation-off"                          # exists once it was switched off
HOLD = f"{RUN}/fan-full"
OLD_UNIT = f"{ROOT}/etc/systemd/system/legion-system.service"     # Checkup's own copy, until `computerctl transfer`
EVENTS = os.environ.get("COMPUTER_MANAGER_EVENTS", "/run/legion-system")
HDMI_FLAG, HDMI_TOOL = f"{EVENTS}/hdmi", f"{ROOT}/usr/local/bin/rtx-hdmi-auto"
WRITEBACK = os.environ.get("COMPUTER_MANAGER_PROC", "/proc") + "/sys/vm/dirty_writeback_centisecs"
POWERD = "nvidia-powerd.service"
CHECK, RECHECK, RETRIES = 2, 15, 5                       # seconds; looks between full re-checks; quick tries when turbo is refused
HOT, COOL = 2, 15                                        # looks in a row before the fans speed up (4 s) and calm down (30 s)
LONG_POWER = f"{SYS}/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw"
NO_TURBO = f"{SYS}/devices/system/cpu/intel_pstate/no_turbo"


def look(path):
    """Also for power/control of PCI devices, which the kernel answers from its own memory"""
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def put(path, value):
    """Write only if the file exists and differs; a refused write is ignored."""
    now = look(path)
    if now is not None and now != str(value):
        try:
            hardware.wr(path, value)
        except OSError:
            pass


class Power:
    def __init__(self, hw, log, sleep=time.sleep):
        self.hw, self.log, self.sleep = hw, log, sleep
        self.s = {}
        self.forget()

    def forget(self):
        self.last = self.last_charger = self.tuned = None
        self.heat = 0                                    # looks in a row that ask for the other fan speed
        self.boost, self.power_before, self.looks, self.tries = False, None, 0, 0
        self.asleep = hardware.time_asleep()
        self.kde_waits = False

    # ---------- switch and settings ----------

    def available(self):
        return self.hw.is_16irx8h() and not os.path.exists(OLD_UNIT)

    def on(self):
        return self.available() and not os.path.exists(OFF)

    def yes(self, name):
        return self.s.get(name) == "yes"

    def num(self, name):
        return number(self.s.get(name)) or 0

    def start(self):
        """At boot, before the login screen: the RTX has to be there by then."""
        self.s = automation.current("system")
        for _ in range(20):
            if self.hw.legion():
                break
            self.sleep(0.5)
        self.log(f"Legion driver at {self.hw.legion()}" if self.hw.legion() else "Legion driver not loaded; leaving the RTX and the fans alone")
        if self.yes("DGPU_WAKE"):
            if not self.yes("WAKE_ALWAYS") and self.card_listed():       # waking a card that's there costs power until it settles
                self.log("the RTX is there; no wake needed")
            else:
                self.wake()
        try:
            os.makedirs(EVENTS, exist_ok=True)
            if self.yes("HDMI_AUTO"):
                open(HDMI_FLAG, "w").close()             # look at the displays once
        except OSError as e:
            self.log("HDMI audio:", e)
        self.forget()
        mode = self.profile()
        self.apply(mode, quick=True)                     # the first step() does the rest: the login screen waits for this
        self.log(f"power automation started: {mode} mode, {'charger' if self.charger() else 'battery'}")

    def set_on(self, on):
        if on and os.path.exists(OFF):
            os.unlink(OFF)
        elif not on:
            os.makedirs(STATE, exist_ok=True)
            open(OFF, "w").close()
        if on:
            self.start()

    def reload(self):
        """The settings changed: undo what's no longer wanted, then apply everything again."""
        new, old = automation.current("system"), self.s
        if old and self.tuned == "battery" and any(old.get(k) == "yes" != new.get(k) for k in ("TUNABLES", "PCI_RPM", "AUDIO_PS", "USB_RPM", "NVME_RPM", "WRITEBACK")):
            self.tunables(False)
        if self.power_before and old.get("RED_PL1") != new.get("RED_PL1"):
            put(LONG_POWER, self.power_before)
            self.power_before = None
        self.s, self.last, self.tuned = new, None, None
        if self.on():
            self.step()

    # ---------- readings ----------

    def profile(self):
        return look(f"{SYS}/firmware/acpi/platform_profile") or ""

    def charger(self):
        """No charger file counts as the charger."""
        for f in sorted(glob.glob(f"{SYS}/class/power_supply/A*/online")):
            return look(f) == "1"
        return True

    def card_listed(self):
        return os.path.exists(f"{SYS}/bus/pci/devices/0000:01:00.0")

    def hottest(self):
        """CPU or RTX, from the Legion's controller: doesn't wake the card"""
        for h in sorted(glob.glob(f"{SYS}/class/hwmon/hwmon*")):
            if rd_safe(f"{h}/name") == "legion_hwmon":
                return max([0] + [(number(rd_safe(l[:-6] + "_input")) or 0) // 1000 for l in glob.glob(f"{h}/temp*_label")
                                  if (rd_safe(l) or "").startswith(("CPU", "GPU"))])
        return 0

    # ---------- the parts ----------

    def wake(self):
        d = self.hw.legion()
        if not self.yes("DGPU_WAKE") or not d or not os.path.exists(f"{d}/notify_dgpu"):
            return
        for path in (f"{d}/notify_dgpu", f"{SYS}/bus/pci/rescan"):
            try:
                hardware.wr(path, 1)
            except OSError:
                pass
            if path.endswith("dgpu"):
                self.sleep(1)
        self.log("RTX wake sent")

    def fans(self, unlock, full):
        d = self.hw.legion()
        if self.yes("FAN_CONTROL") and d and not os.path.exists(HOLD):
            put(f"{d}/fan_unlock", unlock)
            put(f"{d}/fan_fullspeed", full)

    def run(self, *cmd, timeout=10):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            return subprocess.CompletedProcess(cmd, 127, "", str(e))

    def outside(self, *cmd):
        """Something that has to run without this service's sandbox"""
        self.run("systemd-run", "--quiet", "--collect", "--no-block", *cmd)

    def kde_profile(self, mode):
        """Setting it also makes the daemon set the laptop's own power mode. So never while in Custom, which that would end:
        computerctld asks for it just before it goes to Custom."""
        if not self.yes("SYNC_PROFILE") or not os.path.exists(hardware.PPCTL):
            return
        want = {"quiet": "power-saver", "low-power": "power-saver", "balanced": "balanced"}.get(mode, "performance" if self.charger() else "balanced")
        now = self.run(hardware.PPCTL, "get", timeout=2).stdout.strip()
        self.kde_waits = not now                         # right after a start it isn't there yet: again at the next look
        if now and now != want and self.run(hardware.PPCTL, "set", want).returncode == 0:
            self.log(f"KDE's power profile: {want} (was {now})")

    def dynamic_boost(self):
        if not self.yes("POWERD_ON_AC") or not any(os.path.exists(f"{ROOT}{d}/{POWERD}") for d in ("/usr/lib/systemd/system", "/etc/systemd/system")):
            return
        want = self.charger()
        state = self.run(hardware.SYSTEMCTL, "is-active", POWERD).stdout.strip()
        if state in (("active", "activating") if want else ("inactive", "failed")):
            return
        if self.run(hardware.SYSTEMCTL, "--no-block", "start" if want else "stop", POWERD).returncode == 0:
            self.log(f"nvidia-powerd {'started' if want else 'stopped'} (was {state})")

    def tunables(self, battery):
        """Trades a little wake-up time for power. The CPU's energy preference is left out: item 3 owns it."""
        def driver(d):
            return os.path.basename(os.path.realpath(f"{d}/driver")) if os.path.islink(f"{d}/driver") else ""
        control = "auto" if battery else "on"
        if self.yes("PCI_RPM"):
            for d in sorted(glob.glob(f"{SYS}/bus/pci/devices/*")):
                name = driver(d)
                if name in self.s.get("SKIP_DRIVERS", "").split() or (name == "nvme" and not self.yes("NVME_RPM")):
                    continue
                put(f"{d}/power/control", control)
        if self.yes("USB_RPM"):
            for d in sorted(glob.glob(f"{SYS}/bus/usb/devices/*")):
                put(f"{d}/power/control", control)
        if self.yes("AUDIO_PS"):
            put(f"{SYS}/module/snd_hda_intel/parameters/power_save", int(battery))
            put(f"{SYS}/module/snd_hda_intel/parameters/power_save_controller", "Y" if battery else "N")
        if self.yes("WRITEBACK"):
            put(WRITEBACK, 1500 if battery else 500)
        if self.s.get("DESKTOP_USER"):                   # services of yours that only make sense on the charger
            for unit in self.s.get("USER_UNITS", "").split():
                self.outside(hardware.SYSTEMCTL, "--user", "-M", f"{self.s['DESKTOP_USER']}@.host", "stop" if battery else "start", unit)

    def check_tunables(self):
        want = "charger" if self.charger() else "battery"
        if self.yes("TUNABLES") and want != self.tuned:
            self.tunables(want == "battery")
            self.tuned = want
            self.log("device power saving:", "on" if want == "battery" else "off")

    def check_heat(self, mode):
        d = self.hw.legion()
        if not self.yes("PERF_BOOST") or not self.yes("FAN_CONTROL") or not d or mode not in ("performance", "custom") \
                or mode == "performance" and self.yes("PERF_FULLSPEED"):
            self.boost, self.heat = False, 0
            return
        t = self.hottest()
        change = t <= self.num("BOOST_OFF") if self.boost else t >= self.num("BOOST_ON")
        self.heat = self.heat + 1 if change else 0       # the CPU jumps 20 °C within seconds: the fans went on and off 4 times a minute
        if self.heat >= (COOL if self.boost else HOT):
            self.boost, self.heat = not self.boost, 0
            if not os.path.exists(HOLD):
                put(f"{d}/fan_unlock", int(self.boost))
            self.log(f"faster fans {'on' if self.boost else 'off'} at {t} °C")

    def check_power(self, mode, charger):
        want, now = self.num("RED_PL1") * 1000000, number(look(LONG_POWER))
        if want <= 0 or now is None:
            return
        if mode == "performance" and charger:
            if now < want:
                self.power_before = now
                put(LONG_POWER, want)
                self.log(f"performance on the charger: long-term CPU power {now // 1000000} W -> {want // 1000000} W")
        elif self.power_before:                          # the controller's value back, unless it already set its own
            if now == want:
                put(LONG_POWER, self.power_before)
                self.log(f"long-term CPU power back to {self.power_before // 1000000} W")
            self.power_before = None

    def check_hdmi(self):
        if self.yes("HDMI_AUTO") and os.path.exists(HDMI_FLAG) and os.access(HDMI_TOOL, os.X_OK):
            os.unlink(HDMI_FLAG)
            self.outside(HDMI_TOOL)

    def apply(self, mode, quick=False):
        """False if the firmware refused the turbo setting. quick: only the driver files, nothing that asks another service"""
        turbo_off, cap = 0, 0
        if mode in ("quiet", "low-power"):
            turbo_off, cap = 1, self.num("QUIET_CAP")
            self.fans(0, 0)
        elif mode == "balanced":
            cap = self.num("BALANCED_CAP")
            self.fans(0, 0)
        elif mode == "performance" and self.yes("PERF_FULLSPEED"):
            self.fans(1, 1)
        else:
            self.fans(int(self.boost), 0)
        if not quick:
            if mode in ("quiet", "low-power", "balanced", "performance"):
                self.kde_profile(mode)
            else:
                self.kde_waits = False
            self.dynamic_boost()
        self.check_tunables()
        put(NO_TURBO, turbo_off)
        for d in glob.glob(f"{SYS}/devices/system/cpu/cpu*/cpufreq"):
            top = number(look(f"{d}/cpuinfo_max_freq"))
            if top:
                put(f"{d}/scaling_max_freq", min(cap, top) if cap else top)
        return look(NO_TURBO) in (None, str(turbo_off))

    def step(self):
        """Every CHECK seconds"""
        asleep = hardware.time_asleep()
        if asleep - self.asleep > 1:
            self.log("back from sleep")
            self.wake()
            self.last = self.last_charger = self.tuned = None
        self.asleep = asleep
        mode, charger = self.profile(), self.charger()
        self.looks += 1
        if (mode, charger) != (self.last, self.last_charger):
            self.sleep(1)                                # the firmware finishes switching first
            mode = self.profile()
        self.check_power(mode, charger)
        self.check_heat(mode)
        self.check_hdmi()
        if (mode, charger) != (self.last, self.last_charger) or self.looks >= RECHECK or self.tries or self.kde_waits:
            if mode != self.last:
                self.log("power mode:", mode)
            if self.apply(mode):
                self.tries = 0
            elif self.tries < RETRIES:
                self.tries += 1
            else:
                self.log("the firmware refuses the turbo setting; trying again in 30 s")
                self.tries = 0
            self.last, self.last_charger, self.looks = mode, charger, 0
