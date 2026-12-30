"""Computer Manager's hardware layer: the Legion driver (PNP0C09:00) and ideapad_acpi (VPC2004:00) files in sysfs,
and MSI's embedded controller through msi-ec (the full driver from github.com/BeardOverflow/msi-ec; tested against its source).
Everything goes by which files exist, so other Lenovo laptops (such as the V14 G5 IRL, 83HD) get what their drivers offer.

Rule: never wake the RTX to read something. Every read goes through rd(), which refuses anything of the graphics
card's except the three values the kernel answers from its own memory (RTX_SAFE), and anything NVIDIA. The write-only
notify_dgpu file, which does wake the card, is only used by power.py, when the card is missing at boot and after sleep."""
import glob, json, os, re, subprocess, time

SYS = os.environ.get("COMPUTER_MANAGER_SYS", "/sys")
RTX_SAFE = ("vendor", "class", "power/runtime_status")

MODES = {1: "quiet", 2: "balanced", 3: "performance", 255: "custom", 224: "extreme"}
MODE_NUM = {v: k for k, v in MODES.items()}
PPCTL = "/usr/bin/powerprofilesctl"          # power-profiles-daemon, what KDE's power slider uses
PPD = {"quiet": "power-saver", "balanced": "balanced", "performance": "performance", "turbo": "performance"}
SETTABLE_MODES = ("quiet", "balanced", "performance", "custom")
# Driver files whose values were only worked out on the Legion Pro 7 16IRX8H. On another Legion they count as missing.
ONLY_16IRX8H = ("fan_fullspeed", "fan_unlock", "gsync")
PROFILES = {"low-power": "quiet", "quiet": "quiet", "balanced": "balanced", "balanced-performance": "performance",
            "performance": "performance", "custom": "custom", "max-power": "extreme"}

# MSI: msi-ec's shift modes, and what they're called here
SHIFT_MODES = {"eco": "quiet", "comfort": "balanced", "sport": "performance", "turbo": "turbo"}
CHARGE_LEVELS = (60, 80)                     # MSI Center's "best for battery" and "balanced"; off = 100

# key: [(driver, file, inverted)], first one that exists is used
SWITCHES = {
    "charge_limit": [("legion", "battery_conservation", False), ("ideapad", "conservation_mode", False)],
    "rapid_charge": [("legion", "rapidcharge", False)],
    "overdrive": [("legion", "overdrive", False)],
    "fn_lock": [("ideapad", "fn_lock", False), ("legion", "fn_lock", False)],
    "win_lock": [("legion", "winkey", True)],           # the file is 1 while the key works
    "touchpad": [("legion", "touchpad", False), ("ideapad", "touchpad", False)],
    "usb_charging": [("ideapad", "usb_charging", False)],
}

# Laptops where a mode only raises a flag and Lenovo's table in the BIOS has the limits; computerctld applies it (limits.py)
TABLE_LIMITS = ("83HD",)
THERMALD = "/usr/lib/systemd/system/thermald.service"       # does the same job, so the two must not run together
SYSTEMCTL = os.environ.get("COMPUTER_MANAGER_SYSTEMCTL", "/usr/bin/systemctl")

# The Legion's own extras (app/legion/), moved here from stability-tester. Other laptops never get them.
ROOT = os.environ.get("COMPUTER_MANAGER_ROOT", "")            # tests
STATE = os.environ.get("COMPUTER_MANAGER_STATE", "/var/lib/computer-manager")
RUN = os.environ.get("COMPUTER_MANAGER_RUN", "/run/computer-manager")
DEBOUNCE = f"{STATE}/debounce.json"                         # the keyboard filter's options
FILTER_UNIT = "computer-manager-debounce.service"
FILTER_MS = (20, 100, 45)                                   # lowest, highest, normal
LEGION_KEYS = ("camera", "rtx_audio", "keyboard_filter")
LEGION_UNITS = {"keyboard_filter": FILTER_UNIT}


class Refused(Exception):
    """A change that didn't happen, with a sentence for the user."""


def rd(path):
    """The file's text, or None if it doesn't exist. OSError when the driver can't answer."""
    rel = os.path.relpath(path, SYS)
    if rel.startswith("bus/pci/devices/"):
        if rel.split("/", 4)[-1] not in RTX_SAFE:
            raise PermissionError(f"{rel} could wake the graphics card")
    elif "nvidia" in rel or "notify_dgpu" in rel:
        raise PermissionError(f"{rel} could wake the graphics card")
    try:
        with open(path) as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def rd_safe(path):
    try:
        return rd(path)
    except OSError:
        return None


def wr(path, value):
    with open(path, "w") as f:
        f.write(f"{value}\n")


def time_asleep():
    """Seconds this laptop has slept since it started. Unlike the clock, a slow command or a time correction at boot doesn't change it."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)


def number(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


# What the maker writes into the BIOS when it has nothing to say
JUNK = re.compile(r"^(|n/?a|none|unknown|invalid|not (specified|applicable|available)|default string|to be filled.*|system (product name|version|manufacturer|name)|type1.*|"
                  r"o\.?e\.?m\.?|product name|(rev|ver)?[:. ]*[x\d.]+|0+|\*+|all series|standard|chassis.*)$", re.I)
MAKERS = {"lenovo": "Lenovo", "hewlett": "HP", "hp": "HP", "dell": "Dell", "asus": "ASUS", "acer": "Acer", "micro-star": "MSI", "gigabyte": "Gigabyte",
          "asrock": "ASRock", "samsung": "Samsung", "razer": "Razer", "framework": "Framework", "apple": "Apple", "microsoft": "Microsoft", "toshiba": "Toshiba",
          "fujitsu": "Fujitsu", "huawei": "Huawei", "lg electronics": "LG", "intel": "Intel", "qemu": "QEMU"}
# The SMBIOS chassis types: what kind of box the maker says it is
PORTABLE = {8, 9, 10, 11, 14, 30, 31, 32}                    # portable, laptop, notebook, handheld, sub-notebook, tablet, convertible, detachable
STATIONARY = {3, 4, 5, 6, 7, 13, 15, 16, 17, 23, 24, 25, 28, 29, 33, 34, 35, 36}


def batteries():
    """The computer's own batteries, whatever their names (BAT0, BAT1, CMB0, macsmc-battery...). A mouse, pen, gamepad or headset has
    one too: Linux gives those the scope "Device", or they hang off USB or Bluetooth. A backup power supply isn't a battery to Linux."""
    out = []
    for d in sorted(glob.glob(f"{SYS}/class/power_supply/*")):
        if rd_safe(f"{d}/type") != "Battery" or rd_safe(f"{d}/scope") == "Device" or rd_safe(f"{d}/present") == "0":
            continue
        where = os.path.realpath(d).lower()
        if not re.match(r"(bat|cmb)[a-z]*\d*$", os.path.basename(d), re.I) and re.search(r"/usb\d|bluetooth|/uhid|hid", where[len(os.path.realpath(SYS)):]):
            continue
        out.append(d)
    return sorted(out, key=lambda d: (not os.path.basename(d).startswith("BAT"), d))


class Laptop:
    def __init__(self):
        self.graphics_known = None       # firmware graphics value; read once, and again after a change

    # ---------- where things are ----------

    def legion(self):
        # "PNP0C09:00" or "legion", depending on the kernel; PNP0C09:00 exists without the driver too
        for d in [f"{SYS}/bus/platform/devices/PNP0C09:00", f"{SYS}/devices/platform/legion",
                  *sorted(glob.glob(f"{SYS}/bus/platform/drivers/legion/*"))]:
            if os.path.exists(f"{d}/powermode") or os.path.exists(f"{d}/rapidcharge"):
                return d
        return None

    def ideapad(self):
        for d in [f"{SYS}/bus/platform/devices/VPC2004:00", *sorted(glob.glob(f"{SYS}/bus/platform/devices/VPC2004:*"))]:
            if os.path.isdir(d):
                return d
        return None

    def msi(self):
        """msi-ec's folder; only there when the driver knows this laptop's firmware."""
        d = f"{SYS}/devices/platform/msi-ec"
        return d if os.path.isdir(d) else None

    def is_msi(self):
        return "micro-star" in (rd_safe(f"{SYS}/class/dmi/id/sys_vendor") or "").lower()

    def msi_file(self, name):
        p = f"{self.msi()}/{name}" if self.msi() else None
        return p if p and os.path.exists(p) else None

    def charge_file(self):
        """The battery's charge limit in percent, which msi-ec adds."""
        return next(iter(sorted(glob.glob(f"{SYS}/class/power_supply/BAT*/charge_control_end_threshold"))), None) if self.msi() else None

    def file(self, driver, name):
        if driver == "legion" and name in ONLY_16IRX8H and self.is_legion() and not self.is_16irx8h():
            return None
        d = self.legion() if driver == "legion" else self.ideapad()
        p = f"{d}/{name}" if d else None
        return p if p and os.path.exists(p) else None

    def switch_file(self, key):
        for driver, name, inverted in SWITCHES[key]:
            p = self.file(driver, name)
            if p:
                return p, inverted
        return None, False

    # ---------- the on/off switches ----------

    def switch(self, key):
        """{"available", "on" (None = the driver couldn't say), "error"?}"""
        if key == "charge_limit" and self.charge_file():
            v = number(rd_safe(self.charge_file()))
            return {"available": True, "on": None if v is None else 0 < v < 100, "level": v if v and v < 100 else self.charge_level()}
        p, inverted = self.switch_file(key)
        if not p:
            return {"available": False, "on": None}
        try:
            v = number(rd(p))
        except OSError as e:
            return {"available": True, "on": None, "error": e.strerror or str(e)}
        return {"available": True, "on": None if v is None else (v != 0) != inverted}

    def write_checked(self, path, value, want, read, tries=8):
        """Write, then wait until the laptop reports the wanted state."""
        try:
            wr(path, value)
        except OSError as e:
            raise Refused(f"the laptop refused it ({e.strerror or e})") from e
        for i in range(tries):
            if read() == want:
                return
            if i < tries - 1:
                time.sleep(0.2)
        raise Refused("the laptop accepted the request but didn't change")

    # ---------- MSI ----------

    def set_msi(self, name, value):
        p = self.msi_file(name)
        if not p:
            raise Refused("the driver on this laptop doesn't offer this")
        self.write_checked(p, value, value, lambda: rd_safe(p))

    def charge_level(self):
        """The level to stop at when the limit is switched on: the last one that was chosen."""
        try:
            with open(f"{STATE}/charge-level") as f:
                v = number(f.read())
        except OSError:
            v = None
        return v if v in CHARGE_LEVELS else 80

    def set_charge(self, percent):
        p = self.charge_file()
        if not p:
            raise Refused("the driver on this laptop doesn't offer this")
        self.write_checked(p, percent, percent, lambda: number(rd_safe(p)))

    def set_charge_level(self, level):
        """Also switches the limit on."""
        if isinstance(level, bool) or level not in CHARGE_LEVELS:
            raise Refused("the level is " + " or ".join(map(str, CHARGE_LEVELS)))
        self.set_charge(level)
        os.makedirs(STATE, exist_ok=True)
        with open(f"{STATE}/charge-level", "w") as f:
            f.write(f"{level}\n")

    def kbd_backlight(self):
        """A one-colour keyboard light: {"available", "level", "max"}. The Legion's belongs to keyboard-light."""
        d = f"{SYS}/class/leds/msiacpi::kbd_backlight"
        top = number(rd_safe(f"{d}/max_brightness")) if self.msi() else None
        return {"available": bool(top), "level": number(rd_safe(f"{d}/brightness")) if top else None, "max": top or 0}

    def set_kbd_backlight(self, level):
        k = self.kbd_backlight()
        if not k["available"]:
            raise Refused("this laptop's keyboard has no light the driver can set")
        if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= k["max"]:
            raise Refused(f"the level is 0 to {k['max']}")
        self.write_checked(f"{SYS}/class/leds/msiacpi::kbd_backlight/brightness", level, level, lambda: self.kbd_backlight()["level"])

    def fn_left(self):
        """Which of the Fn and Windows keys is the left one"""
        p = self.msi_file("fn_key")
        v = rd_safe(p) if p else None
        return {"available": bool(p), "on": {"left": True, "right": False}.get(v)}

    def msi_camera(self):
        """On when Fn+F6 has it on and it isn't blocked. Blocked, Fn+F6 can't bring it back."""
        cam, block = (rd_safe(self.msi_file(n)) if self.msi_file(n) else None for n in ("webcam", "webcam_block"))
        if cam is None or block is None:
            return {"available": False, "on": None}
        return {"available": True, "on": cam == "on" and block == "off" and not os.path.exists(f"{ROOT}/var/lib/webcam-switch/off")}

    def set_msi_camera(self, on):
        if on and os.path.exists(f"{ROOT}/var/lib/webcam-switch/off"):
            raise Refused("Checkup's Webcam Switch has it off: sudo webcam on")
        self.set_msi("webcam_block", "off" if on else "on")
        if on:
            self.set_msi("webcam", "on")

    def set_switch(self, key, on):
        if key == "charge_limit" and self.charge_file():
            return self.set_charge(self.charge_level() if on else 100)
        p, inverted = self.switch_file(key)
        if not p:
            raise Refused("the driver on this laptop doesn't offer this")
        # charge limit and rapid charging exclude each other: the other one goes off first
        other = {"charge_limit": "rapid_charge", "rapid_charge": "charge_limit"}.get(key)
        if on and other and self.switch(other)["on"]:
            self.set_switch(other, False)
        self.write_checked(p, int(on != inverted), on, lambda: self.switch(key)["on"])

    # ---------- power mode ----------

    def mode(self):
        if self.msi_file("shift_mode"):
            return SHIFT_MODES.get(rd_safe(self.msi_file("shift_mode")))       # "unspecified" until one was chosen
        p = self.file("legion", "powermode")
        if p:
            m = MODES.get(number(rd_safe(p)))
            if m:
                return m
        return PROFILES.get(rd_safe(f"{SYS}/firmware/acpi/platform_profile") or "")

    def modes(self):
        if self.msi_file("shift_mode"):
            offered = (rd_safe(f"{self.msi()}/available_shift_modes") or "").split()
            return [name for m, name in SHIFT_MODES.items() if m in offered]
        if self.file("legion", "powermode"):
            # Custom without limits of its own (tuning.py) is up to the firmware, and nobody has tried that on another Legion
            return [m for m in SETTABLE_MODES if m != "custom" or self.is_16irx8h() or not self.is_legion()]
        offered = (rd_safe(f"{SYS}/firmware/acpi/platform_profile_choices") or "").split()
        # the kernel never accepts "custom" through this file
        return [m for m in SETTABLE_MODES if m != "custom" and any(PROFILES.get(c) == m for c in offered)]

    def blocked_modes(self):
        """{mode: why} for modes the laptop has but won't go to right now. A Legion's firmware only allows Performance on the
        charger (seen on the 16IRX8H, 2026-12-24)."""
        if self.is_legion() and self.battery()["charger"] is False:
            return {"performance": "Performance needs the charger."}
        return {}

    def set_mode(self, mode):
        if mode not in self.modes():
            raise Refused(f"this laptop doesn't offer {mode} mode")
        p = self.file("legion", "powermode")
        if self.msi_file("shift_mode"):
            p, value = self.msi_file("shift_mode"), next(m for m, name in SHIFT_MODES.items() if name == mode)
        elif p:
            value = MODE_NUM[mode]
        else:
            p = f"{SYS}/firmware/acpi/platform_profile"
            offered = (rd_safe(f"{p}_choices") or "").split()
            value = next(c for c in offered if PROFILES.get(c) == mode)
        self.write_checked(p, value, mode, self.mode)
        self.sync_kde(mode)

    def sync_kde(self, mode):
        """Tell power-profiles-daemon the same mode, for KDE's slider and the processor's own power preference. It
        doesn't follow the file by itself. On the 16IRX8H, power.py does this (it also looks at the charger)."""
        if self.is_16irx8h() or mode not in PPD or not os.path.exists(PPCTL):
            return
        try:
            r = subprocess.run([PPCTL, "set", PPD[mode]], capture_output=True, text=True, timeout=5)
            problem = r.stderr.strip() if r.returncode else ""
        except (OSError, subprocess.TimeoutExpired) as e:
            problem = str(e)
        if problem:
            print("the power mode changed, but KDE's power profile didn't:", problem, flush=True)

    # ---------- systemd ----------

    def unit_runs(self, unit):
        return os.path.isdir(f"{SYS}/fs/cgroup/system.slice/{unit}")

    def systemctl(self, *args, timeout=10):
        try:
            r = subprocess.run([SYSTEMCTL, *args], capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Refused(str(e)) from e
        if r.returncode:
            raise Refused((r.stderr.strip().splitlines() or ["systemctl failed"])[-1])

    # ---------- the Legion's own extras: camera, RTX HDMI audio, keyboard filter ----------

    def filter_args(self):
        try:
            with open(DEBOUNCE) as f:
                v = json.load(f)
            return [str(x) for x in v] if isinstance(v, list) else []
        except (OSError, ValueError):
            return []

    def filter_ms(self):
        a = self.filter_args()
        try:
            return round(float(a[a.index("--ms") + 1]))
        except (ValueError, IndexError):
            return FILTER_MS[2]

    def extra(self, key):
        if key == "camera" and self.msi():
            return self.msi_camera()
        if not self.is_legion():
            return {"available": False, "on": None}
        if key == "camera":
            return {"available": True, "on": not os.path.exists(f"{ROOT}/var/lib/webcam-switch/off")}
        if key == "rtx_audio":                       # the flag only: never touches the card
            managed = os.path.exists(f"{STATE}/rtx-audio-managed")
            return {"available": True, "on": not managed or os.path.exists(f"{ROOT}/etc/rtx-hdmi-audio")}
        return {"available": True, "on": self.unit_runs(FILTER_UNIT), "ms": self.filter_ms()}

    def job(self, name):
        """Something this service may not do itself; see computer-manager-job."""
        if not self.is_legion():
            raise Refused("this only works on a Legion")
        try:
            self.systemctl("start", f"computer-manager-job@{name}.service", timeout=60)
        except Refused as e:
            try:
                with open(f"{RUN}/job-error") as f:
                    raise Refused(f.read().strip() or str(e)) from e
            except OSError:
                raise e

    def set_extra(self, key, on):
        if key == "camera" and self.msi():
            return self.set_msi_camera(on)
        if not self.is_legion():
            raise Refused("this only works on a Legion")
        if key in LEGION_UNITS:
            self.systemctl("enable" if on else "disable", "--now", LEGION_UNITS[key], timeout=40)
        else:
            self.job(f"{'camera' if key == 'camera' else 'rtx-audio'}-{'on' if on else 'off'}")
        if self.extra(key)["on"] != on:
            raise Refused("it didn't change")

    def set_filter_ms(self, ms):
        if not self.is_legion():
            raise Refused("this only works on a Legion")
        if isinstance(ms, bool) or not isinstance(ms, int) or not FILTER_MS[0] <= ms <= FILTER_MS[1]:
            raise Refused(f"the time has to be {FILTER_MS[0]} to {FILTER_MS[1]} ms")
        a = self.filter_args()
        while "--ms" in a:
            i = a.index("--ms")
            del a[i:i + 2]
        os.makedirs(STATE, exist_ok=True)
        with open(DEBOUNCE + ".tmp", "w") as f:
            json.dump(["--ms", str(ms), *a], f)
        os.replace(DEBOUNCE + ".tmp", DEBOUNCE)
        if self.unit_runs(FILTER_UNIT):
            self.systemctl("restart", FILTER_UNIT)

    def allow_serial(self):
        """Fn+N shows the serial number, like Windows; the kernel makes it root-only at every boot."""
        p = f"{SYS}/class/dmi/id/product_serial"
        if self.is_legion() and os.path.exists(p):
            os.chmod(p, 0o444)

    # ---------- Lenovo's power limits (limits.py) ----------

    def has_table_limits(self):
        return not self.is_legion() and rd_safe(f"{SYS}/class/dmi/id/product_name") in TABLE_LIMITS

    def thermald_off(self):
        if os.path.exists(THERMALD) and (self.unit_runs("thermald.service") or
                                         os.path.lexists(f"{ROOT}/etc/systemd/system/multi-user.target.wants/thermald.service")):
            self.systemctl("disable", "--now", "thermald.service")
            return True
        return False

    # ---------- fans ----------

    def fan_full(self):
        if self.msi_file("cooler_boost"):
            return {"available": True, "on": {"on": True, "off": False}.get(rd_safe(self.msi_file("cooler_boost")))}
        p = self.file("legion", "fan_fullspeed")
        if not p:
            return {"available": False, "on": None}
        v = number(rd_safe(p))
        return {"available": True, "on": None if v is None else v != 0}

    def fan_unlock(self, value=None):
        p = self.file("legion", "fan_unlock")
        if p and value is not None:
            try:
                wr(p, value)
            except OSError:
                pass
        return number(rd_safe(p)) if p else None

    # ---------- graphics mode ----------

    def graphics(self, fresh=False):
        """hybrid / discrete as the firmware has it (gsync: 1 = hybrid)."""
        if fresh or self.graphics_known is None:
            p = self.file("legion", "gsync")
            v = number(rd_safe(p)) if p else None
            self.graphics_known = None if v is None else ("hybrid" if v else "discrete")
        return self.graphics_known

    def set_graphics(self, mode):
        p = self.file("legion", "gsync")
        if not p:
            raise Refused("the driver on this laptop doesn't offer this; use the BIOS setup instead")
        if mode not in ("hybrid", "discrete"):
            raise Refused("graphics mode is hybrid or discrete")
        try:
            wr(p, int(mode == "hybrid"))
        except OSError as e:
            raise Refused(f"the laptop refused it ({e.strerror or e}); use the BIOS setup instead") from e
        self.graphics_known = None       # some firmware reports the new mode at once, some after the restart

    # ---------- readings ----------

    def rtx(self):
        """"active", "suspended", "off" (a Legion's card, not on the bus), or None: this laptop has none."""
        for d in glob.glob(f"{SYS}/bus/pci/devices/*"):
            if rd_safe(f"{d}/vendor") == "0x10de" and (rd_safe(f"{d}/class") or "").startswith("0x03"):
                return rd_safe(f"{d}/power/runtime_status") or "unknown"
        return "off" if self.is_legion() else None

    def sensors(self, rtx):
        out = {"cpu_temp": None, "gpu_temp": None, "fans": []}
        if self.msi_file("cpu/realtime_temperature"):          # all from the embedded controller, never from the card
            read = lambda n: number(rd_safe(self.msi_file(n))) if self.msi_file(n) else None
            out["cpu_temp"] = read("cpu/realtime_temperature") or None
            out["gpu_temp"] = (read("gpu/realtime_temperature") or None) if rtx == "active" else None
            out["fans"] = [{"name": n, "rpm": v} for n, v in (("CPU fan", read("cpu/realtime_fan_speed")),
                                                               ("GPU fan", read("gpu/realtime_fan_speed"))) if v is not None]
            return out
        for h in glob.glob(f"{SYS}/class/hwmon/hwmon*"):
            if rd_safe(f"{h}/name") != "legion_hwmon":
                continue
            for lab in sorted(glob.glob(f"{h}/temp*_label")):
                name = rd_safe(lab) or ""
                key = "cpu_temp" if name.startswith("CPU") else "gpu_temp" if name.startswith("GPU") else None
                # it comes from the embedded controller, but a sleeping card has no temperature worth asking for
                if not key or (key == "gpu_temp" and rtx != "active"):
                    continue
                v = number(rd_safe(lab[:-6] + "_input"))
                out[key] = round(v / 1000) if v else None
            for f in sorted(glob.glob(f"{h}/fan*_input")):
                v = number(rd_safe(f))
                if v is not None:
                    out["fans"].append({"name": rd_safe(f[:-6] + "_label") or "Fan", "rpm": v})
            return out
        for h in glob.glob(f"{SYS}/class/hwmon/hwmon*"):        # no Legion driver: the processor's own sensor
            if rd_safe(f"{h}/name") in ("coretemp", "k10temp"):
                v = number(rd_safe(f"{h}/temp1_input"))
                out["cpu_temp"] = round(v / 1000) if v else None
        return out

    def is_legion(self):
        """Any Legion"""
        return "legion" in (rd_safe(f"{SYS}/class/dmi/id/product_version") or "").lower()

    def is_16irx8h(self):
        """The Legion Pro 7 16IRX8H (machine type 82WQ). Whatever was measured on that laptop is only for that laptop: the power
        automation, Tuning, fans at full speed, the graphics mode, the keyboard's lighting and the macro keys."""
        d = f"{SYS}/class/dmi/id"
        return self.is_legion() and ("16irx8h" in rd_safe(f"{d}/product_version").lower() or (rd_safe(f"{d}/product_name") or "").upper().startswith("82WQ"))

    def battery(self):
        out = {"percent": None, "state": None, "charger": None, "watts": None, "health": None}
        own = batteries()[:1]
        for d in sorted(glob.glob(f"{SYS}/class/power_supply/*")):
            kind = rd_safe(f"{d}/type")
            if kind == "Mains":
                out["charger"] = bool(out["charger"]) or rd_safe(f"{d}/online") == "1"
            elif kind == "Battery" and d in own and out["percent"] is None:
                out["percent"], out["state"] = number(rd_safe(f"{d}/capacity")), rd_safe(f"{d}/status")
                w = number(rd_safe(f"{d}/power_now"))
                out["watts"] = round(w / 1e6, 1) if w is not None else None
                for unit in ("energy", "charge"):
                    full, design = (number(rd_safe(f"{d}/{unit}_{x}")) for x in ("full", "full_design"))
                    if full and design:
                        out["health"] = round(100 * full / design)
                        break
        return out

    def kind(self):
        """"laptop" or "desktop". A battery settles it; without one, what the maker wrote down (a laptop's battery can be out or dead)."""
        return "laptop" if batteries() or number(rd_safe(f"{SYS}/class/dmi/id/chassis_type")) in PORTABLE else "desktop"

    def model(self):
        return dict(self.names(), kind=self.kind(), tuned=self.is_16irx8h())

    def names(self):
        d = f"{SYS}/class/dmi/id"
        def say(f):
            v = " ".join((rd_safe(f"{d}/{f}") or "").split())
            return "" if JUNK.match(v) else v
        def maker(f):
            v = say(f)
            known = next((m for k, m in MAKERS.items() if v.lower().startswith(k)), None)
            return known or re.sub(r"[ ,]+(inc|corp|corporation|co|ltd|limited|gmbh|llc|computer|technology|international)\b.*$", "", v, flags=re.I)
        def full(who, what):
            return what if what.lower().startswith(who.lower()) else f"{who} {what}".strip()
        if self.is_msi():                                       # its product_version is only "REV:1.0"
            return {"name": f"MSI {rd_safe(f'{d}/product_name') or ''}".strip(), "type": rd_safe(f"{d}/board_name") or "",
                    "bios": rd_safe(f"{d}/bios_version") or "", "legion": False}
        bios, who = rd_safe(f"{d}/bios_version") or "", maker("sys_vendor")
        if who in ("Lenovo", "") and say("product_version"):    # Lenovo's product_name is only the machine type
            return {"name": say("product_version"), "type": say("product_name"), "bios": bios, "legion": self.is_legion()}
        if say("product_name"):
            return {"name": full(who, say("product_name")), "type": say("board_name"), "bios": bios, "legion": self.is_legion()}
        if say("board_name"):                                    # built from parts: the mainboard is its name
            return {"name": full(maker("board_vendor"), say("board_name")), "type": "", "bios": bios, "legion": False}
        return {"name": "This computer", "type": "", "bios": bios, "legion": False}

    def read_files(self):
        """Every driver file the service reads, for `computerctl check`."""
        files = []
        for key in SWITCHES:
            p, _ = self.switch_file(key)
            if p:
                files.append(p)
        files += [p for p in (self.file("legion", n) for n in ("powermode", "fan_fullspeed", "fan_unlock", "gsync")) if p]
        for h in glob.glob(f"{SYS}/class/hwmon/hwmon*"):
            if rd_safe(f"{h}/name") == "legion_hwmon":
                files += sorted(glob.glob(f"{h}/temp*_input") + glob.glob(f"{h}/fan*_input"))
        files += [p for p in map(self.msi_file, ("shift_mode", "cooler_boost", "webcam", "webcam_block", "fn_key", "cpu/realtime_temperature",
                                                 "cpu/realtime_fan_speed", "gpu/realtime_temperature", "gpu/realtime_fan_speed")) if p]
        if self.charge_file():
            files.append(self.charge_file())
        if self.kbd_backlight()["available"]:
            files.append(f"{SYS}/class/leds/msiacpi::kbd_backlight/brightness")
        if self.has_table_limits():
            files += sorted(glob.glob(f"{SYS}/bus/platform/devices/INTC*/odvp*"))
        return files + [p for p in [f"{SYS}/firmware/acpi/platform_profile"] if os.path.exists(p)]
