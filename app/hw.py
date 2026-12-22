"""Laptop Control's hardware layer: the Legion driver (PNP0C09:00) and ideapad_acpi (VPC2004:00) files in sysfs.
Everything goes by which files exist, so other Lenovo laptops (such as the V14 G5 IRL, 83HD) get what their drivers offer.

Rule: never wake the RTX to read something. Every read goes through rd(), which refuses anything of the graphics
card's except the three values the kernel answers from its own memory (RTX_SAFE), and anything NVIDIA. The write-only
notify_dgpu file, which does wake the card, is never used."""
import glob, json, os, subprocess, time

SYS = os.environ.get("LAPTOP_CONTROL_SYS", "/sys")
RTX_SAFE = ("vendor", "class", "power/runtime_status")

MODES = {1: "quiet", 2: "balanced", 3: "performance", 255: "custom", 224: "extreme"}
MODE_NUM = {v: k for k, v in MODES.items()}
PPCTL = "/usr/bin/powerprofilesctl"          # power-profiles-daemon, what KDE's power slider uses
PPD = {"quiet": "power-saver", "balanced": "balanced", "performance": "performance"}
SETTABLE_MODES = ("quiet", "balanced", "performance", "custom")
PROFILES = {"low-power": "quiet", "quiet": "quiet", "balanced": "balanced", "balanced-performance": "performance",
            "performance": "performance", "custom": "custom", "max-power": "extreme"}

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

# Laptops where a mode only raises a flag, and Intel's thermal software sets the watts from Lenovo's table in the BIOS.
# On Linux that's thermald. The value is the CPU type the Performance limits ask for (odvp15; 6 = i7, 4 = i5, 3 = i3).
TABLE_LIMITS = {"83HD": (6, 4, 3)}
THERMALD = "/usr/lib/systemd/system/thermald.service"
SYSTEMCTL = os.environ.get("LAPTOP_CONTROL_SYSTEMCTL", "/usr/bin/systemctl")

# The Legion's own extras (app/legion/), moved here from stability-tester. Other laptops never get them.
ROOT = os.environ.get("LAPTOP_CONTROL_ROOT", "")            # tests
STATE = os.environ.get("LAPTOP_CONTROL_STATE", "/var/lib/laptop-control")
RUN = os.environ.get("LAPTOP_CONTROL_RUN", "/run/laptop-control")
DEBOUNCE = f"{STATE}/debounce.json"                         # the keyboard filter's options
FILTER_UNIT = "laptop-control-debounce.service"
FILTER_MS = (20, 100, 45)                                   # lowest, highest, normal
LEGION_KEYS = ("camera", "rtx_audio", "keyboard_filter")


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


def number(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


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

    def file(self, driver, name):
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

    def set_switch(self, key, on):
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
        p = self.file("legion", "powermode")
        if p:
            m = MODES.get(number(rd_safe(p)))
            if m:
                return m
        return PROFILES.get(rd_safe(f"{SYS}/firmware/acpi/platform_profile") or "")

    def modes(self):
        if self.file("legion", "powermode"):
            return list(SETTABLE_MODES)
        offered = (rd_safe(f"{SYS}/firmware/acpi/platform_profile_choices") or "").split()
        # the kernel never accepts "custom" through this file
        return [m for m in SETTABLE_MODES if m != "custom" and any(PROFILES.get(c) == m for c in offered)]

    def set_mode(self, mode):
        if mode not in self.modes():
            raise Refused(f"this laptop doesn't offer {mode} mode")
        p = self.file("legion", "powermode")
        if p:
            value = MODE_NUM[mode]
        else:
            p = f"{SYS}/firmware/acpi/platform_profile"
            offered = (rd_safe(f"{p}_choices") or "").split()
            value = next(c for c in offered if PROFILES.get(c) == mode)
        self.write_checked(p, value, mode, self.mode)
        self.sync_kde(mode)

    def sync_kde(self, mode):
        """Tell power-profiles-daemon the same mode, for KDE's slider and the processor's own power preference. It
        doesn't follow the file by itself. On a Legion, legion-system does this (it also looks at the charger)."""
        if self.is_legion() or mode not in PPD or not os.path.exists(PPCTL):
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
        if not self.is_legion():
            return {"available": False, "on": None}
        if key == "camera":
            return {"available": True, "on": not os.path.exists(f"{ROOT}/var/lib/webcam-switch/off")}
        if key == "rtx_audio":                       # the flag only: never touches the card
            managed = os.path.exists(f"{STATE}/rtx-audio-managed")
            return {"available": True, "on": not managed or os.path.exists(f"{ROOT}/etc/rtx-hdmi-audio")}
        return {"available": True, "on": self.unit_runs(FILTER_UNIT), "ms": self.filter_ms()}

    def job(self, name):
        """Something this service may not do itself; see laptop-control-job."""
        if not self.is_legion():
            raise Refused("this only works on a Legion")
        try:
            self.systemctl("start", f"laptop-control-job@{name}.service", timeout=60)
        except Refused as e:
            try:
                with open(f"{RUN}/job-error") as f:
                    raise Refused(f.read().strip() or str(e)) from e
            except OSError:
                raise e

    def set_extra(self, key, on):
        if not self.is_legion():
            raise Refused("this only works on a Legion")
        if key == "keyboard_filter":
            self.systemctl("enable" if on else "disable", "--now", FILTER_UNIT)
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

    # ---------- Lenovo's power limits (thermald) ----------

    def limits(self):
        """{"available", "on": thermald running, "watts": long-term CPU limit, "full": False once the CPU type is lost}.
        The kernel's switch to Balanced (DYTC 0x1ff) clears the CPU type, and Performance then gets Balanced's limits
        until the next restart."""
        types = TABLE_LIMITS.get(rd_safe(f"{SYS}/class/dmi/id/product_name") or "")
        flags = sorted(glob.glob(f"{SYS}/bus/platform/devices/INTC*/odvp15"))
        if self.is_legion() or not types or not flags:
            return {"available": False, "on": None, "watts": None, "full": None}
        cpu = number(rd_safe(flags[0]))
        watts = None
        for zone in ("intel-rapl-mmio:0", "intel-rapl:0"):
            uw = number(rd_safe(f"{SYS}/class/powercap/{zone}/constraint_0_power_limit_uw"))
            if uw:
                watts = round(uw / 1e6)
                break
        return {"available": True, "on": self.unit_runs("thermald.service"),
                "watts": watts, "full": None if cpu is None else cpu in types}

    def set_limits(self, on, wait=5):
        if not self.limits()["available"]:
            raise Refused("this laptop's power modes don't work that way")
        if on and not os.path.exists(THERMALD):
            raise Refused("thermald isn't installed: sudo pacman -S thermald")
        self.systemctl("enable" if on else "disable", "--now", "--no-block", "thermald.service")
        end = time.monotonic() + wait
        while wait and self.limits()["on"] != on:
            if time.monotonic() > end:
                raise Refused("thermald didn't " + ("start" if on else "stop") + ": journalctl -u thermald -b")
            time.sleep(0.2)

    # ---------- fans ----------

    def fan_full(self):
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
        return "legion" in (rd_safe(f"{SYS}/class/dmi/id/product_version") or "").lower()

    def battery(self):
        out = {"percent": None, "state": None, "charger": None, "watts": None, "health": None}
        for d in sorted(glob.glob(f"{SYS}/class/power_supply/*")):
            kind = rd_safe(f"{d}/type")
            if kind == "Mains":
                out["charger"] = bool(out["charger"]) or rd_safe(f"{d}/online") == "1"
            elif kind == "Battery" and os.path.basename(d).startswith("BAT") and out["percent"] is None:
                out["percent"], out["state"] = number(rd_safe(f"{d}/capacity")), rd_safe(f"{d}/status")
                w = number(rd_safe(f"{d}/power_now"))
                out["watts"] = round(w / 1e6, 1) if w is not None else None
                for unit in ("energy", "charge"):
                    full, design = (number(rd_safe(f"{d}/{unit}_{x}")) for x in ("full", "full_design"))
                    if full and design:
                        out["health"] = round(100 * full / design)
                        break
        return out

    def model(self):
        d = f"{SYS}/class/dmi/id"
        return {"name": rd_safe(f"{d}/product_version") or "", "type": rd_safe(f"{d}/product_name") or "",
                "bios": rd_safe(f"{d}/bios_version") or "", "legion": self.is_legion()}

    def read_files(self):
        """Every driver file the service reads, for `laptopctl check`."""
        files = []
        for key in SWITCHES:
            p, _ = self.switch_file(key)
            if p:
                files.append(p)
        files += [p for p in (self.file("legion", n) for n in ("powermode", "fan_fullspeed", "fan_unlock", "gsync")) if p]
        for h in glob.glob(f"{SYS}/class/hwmon/hwmon*"):
            if rd_safe(f"{h}/name") == "legion_hwmon":
                files += sorted(glob.glob(f"{h}/temp*_input") + glob.glob(f"{h}/fan*_input"))
        if self.limits()["available"]:
            files += sorted(glob.glob(f"{SYS}/bus/platform/devices/INTC*/odvp15"))
        return files + [f"{SYS}/firmware/acpi/platform_profile"]
