"""The Legion's own tuning: power limits, a fan curve and the RTX's clocks. computerctld runs it.

Limits and curve belong to Custom mode. In the other modes power.py and the firmware decide, so the two never set
the same thing. The driver (legion_laptop) keeps every power limit inside the range the firmware gives for the mode, and
what it made of a value is read back and shown.

The card's values are only read or written while the RTX is awake for something else (runtime_status says so)."""
import glob, json, os, time
import hw as hardware
from hw import RUN, STATE, SYS, Refused, number, rd, rd_safe

FILE = f"{STATE}/tuning.json"
BEFORE = f"{RUN}/tuning-before"                          # Lenovo's values, from before the first change in this Custom session
GPU_RESULT = f"{RUN}/gpu-tuning.json"                    # what legion/gpu-tuning found
GPU_MARK = f"{STATE}/gpu-clocks-running"                 # the boot that runs with other clocks; left behind by a crash
GPU_UNIT = "computer-manager-gpu.service"
BOOT_ID = os.environ.get("COMPUTER_MANAGER_BOOT_ID", "/proc/sys/kernel/random/boot_id")
SETTLE = 4                                               # seconds after a mode change until the firmware has finished; then one extra look
CHECK, AGAIN, AWAKE = 3, 30, 3                           # seconds between looks, between re-reads; looks the RTX has to be awake

# key: (driver file, lowest, highest, unit, the card's). 157 W is Intel's own maximum for the 13900HX.
LIMITS = {
    "cpu_long": ("cpu_longterm_powerlimit", 35, 157, "W", False),
    "cpu_short": ("cpu_shortterm_powerlimit", 35, 200, "W", False),
    "cpu_both": ("cpu_cross_loading_powerlimit", 35, 157, "W", False),
    "cpu_tau": ("cpu_l1_tau", 1, 56, "s", False),
    "cpu_temp": ("cpu_temperature_limit", 75, 100, "°C", False),
    "gpu_base": ("gpu_ctgp_powerlimit", 60, 150, "W", True),             # with gpu_boost 175 W, the most a laptop RTX is made for
    "gpu_boost": ("gpu_ppab_powerlimit", 0, 25, "W", True),
    "gpu_temp": ("gpu_temperature_limit", 70, 87, "°C", True),
}
FULL_POWER = {"gpu_base": 150, "gpu_boost": 25}         # accepted by the 16IRX8H with an RTX 4090: 125 -> 167 fps in the same scene (2026-12-23)
CLOCKS = {"core": 300, "mem": 1500}                      # MHz on top of normal; the NVIDIA driver has its own limit too
POINTS = 10
IGNORES_CURVE = ("KWCN",)                                # BIOS of the 16IRX8H: takes a curve without an error and keeps its own (2026-12-23)
LEVEL_MIN = (1, 1, 1, 1, 1, 1, 1, 3, 6, 8)               # the hottest steps can't be made quiet
NORMAL_CURVE = tuple(range(1, 11))                       # Lenovo's: step 1 = level 1 ... step 10 = level 10
EMPTY = {"on": False, "values": {}, "curve": None, "clocks": {"core": 0, "mem": 0}, "clocks_on": False, "stopped": False}


def whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def check(new):
    """The settings with only valid values, or Refused."""
    if not isinstance(new, dict):
        raise Refused("bad settings")
    out = json.loads(json.dumps(EMPTY))
    for key in ("on", "clocks_on", "stopped"):
        if not isinstance(new.get(key, False), bool):
            raise Refused("bad settings")
        out[key] = new.get(key, False)
    for key, v in (new.get("values") or {}).items():
        if key not in LIMITS:
            raise Refused(f"there's no limit called {key}")
        _, low, high, unit, _ = LIMITS[key]
        if not whole(v, low, high):
            raise Refused(f"{key} goes from {low} to {high} {unit}")
        out["values"][key] = v
    a, b = (out["values"].get(k) for k in ("cpu_long", "cpu_short"))
    if a and b and a > b:
        raise Refused("the CPU's short limit has to be at least its long one")
    curve = new.get("curve")
    if curve is not None:
        if not isinstance(curve, list) or len(curve) != POINTS or not all(whole(v, 1, 10) for v in curve):
            raise Refused("a fan curve is ten levels from 1 to 10")
        if any(x > y for x, y in zip(curve, curve[1:])):
            raise Refused("the fans can't get slower as it gets hotter")
        low = [i + 1 for i in range(POINTS) if curve[i] < LEVEL_MIN[i]]
        if low:
            raise Refused(f"step {low[0]} has to be at least level {LEVEL_MIN[low[0] - 1]}, so the laptop can't overheat quietly")
        out["curve"] = curve
    clocks = new.get("clocks") or {}
    for key, high in CLOCKS.items():
        v = clocks.get(key, 0)
        if not whole(v, 0, high):
            raise Refused(f"the RTX's {'memory' if key == 'mem' else 'core'} goes from 0 to {high} MHz extra")
        out["clocks"][key] = v
    return out


def load_json(path):
    try:
        with open(path) as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def boot():
    try:
        with open(BOOT_ID) as f:
            return f.read().strip()
    except OSError:
        return ""


class Tuner:
    def __init__(self, hw, log):
        self.hw, self.log = hw, log
        try:
            self.set = check(load_json(FILE))
        except Refused:
            self.set = check({})
        self.done = {}                                   # key: what the laptop made of it, in this Custom session
        self.failed = {}
        self.read_at, self.awake, self.clocks_done, self.asleep = 0, 0, False, hardware.time_asleep()
        self.look_at = None                              # one extra look, shortly after a mode change
        self.clear = False                               # the overclock was switched off, but the card hasn't been told yet
        if os.path.exists(GPU_MARK):
            try:
                with open(GPU_MARK) as f:
                    then = f.read().strip()
            except OSError:
                then = ""
            if then != boot():                           # it ended without a normal shutdown while the card was overclocked
                self.set.update(clocks_on=False, stopped=True)
                self.save()
                os.unlink(GPU_MARK)
                log("the laptop stopped unexpectedly while the RTX was overclocked, so that's switched off")

    def save(self):
        save_json(FILE, self.set)

    # ---------- what's there ----------

    def file(self, key):
        return self.hw.file("legion", LIMITS[key][0])

    def hwmon(self):
        return next((h for h in sorted(glob.glob(f"{SYS}/class/hwmon/hwmon*")) if rd_safe(f"{h}/name") == "legion_hwmon"), None)

    def curve_files(self):
        """The ten files, if this driver counts in levels. Older versions wrote percentages here, which this fan controller
        misreads: the fans then run near the top all the time."""
        if (rd_safe(f"{SYS}/class/dmi/id/bios_version") or "").startswith(IGNORES_CURVE):
            return []
        unit = self.hw.file("legion", "fancurve_speed_unit")
        h = self.hwmon()
        if not unit or not h or rd_safe(unit) != "level":
            return []
        files = [f"{h}/pwm1_auto_point{i}_pwm" for i in range(1, POINTS + 1)]
        return files if all(map(os.path.exists, files)) else []

    def no_curve(self):
        """Why there's no curve to set, or \"\""""
        if self.curve_files():
            return ""
        if (rd_safe(f"{SYS}/class/dmi/id/bios_version") or "").startswith(IGNORES_CURVE):
            return "this laptop's fan controller ignores a curve of your own"
        return "this version of the Legion driver can't set a curve for this fan controller"

    def curve_now(self):
        try:
            return [round(number(rd(f)) * 10 / 255) for f in self.curve_files()] or None
        except (OSError, TypeError):
            return None

    def usable(self):
        return self.hw.is_16irx8h() and bool(self.hw.legion())

    def awake_now(self):
        return self.hw.rtx() == "active"

    def busy(self):
        """Is there anything to watch?"""
        return self.usable() and (self.set["on"] or self.set["clocks_on"] or self.clear)

    def read(self, key):
        try:
            return number(rd(self.file(key)))
        except (OSError, TypeError):
            return None

    def status(self):
        if not self.usable():
            return {"available": False}
        awake, before = self.awake_now(), load_json(BEFORE)
        out = {"available": True, "custom": self.hw.mode() == "custom", "settings": self.set, "rtx_awake": awake, "limits": {}, "full": FULL_POWER,
               "cpu_watts": self.cpu_watts()}
        for key, (_, low, high, unit, card) in LIMITS.items():
            if not self.file(key):
                continue
            out["limits"][key] = {"low": low, "high": high, "unit": unit, "now": self.read(key) if awake or not card else None,
                                  "normal": before.get("values", {}).get(key), "problem": self.failed.get(key, ""),
                                  "waits": card and not awake}
        files = self.curve_files()
        rpm = self.hw.file("legion", "fan1_level_rpm_table")
        speeds = [int(x) for x in (rd_safe(rpm) or "").replace(",", " ").split() if x.isdigit()] if rpm else []
        out["curve"] = {"available": bool(files), "why": self.no_curve(), "now": self.curve_now() if files else None, "normal": self.normal_curve(before), "low": list(LEVEL_MIN),
                        "rpm": speeds if len(speeds) == POINTS else [], "problem": self.failed.get("curve", "")}
        out["clocks"] = {"high": CLOCKS, **load_json(GPU_RESULT)}
        return out

    def normal_curve(self, before):
        """The laptop's own: from before the first change, or what it has now. (The 16IRX8H's is 1 2 3 4 5 6 7 8 8 8.)"""
        now = before.get("curve") or (None if self.set["on"] and self.set["curve"] else self.curve_now())
        return now if now and all(now) and all(x >= low for x, low in zip(now, LEVEL_MIN)) else list(NORMAL_CURVE)

    def cpu_watts(self):
        """The processor's long limit as the processor itself has it"""
        uw = number(rd_safe(f"{SYS}/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw"))
        return round(uw / 1e6) if uw else None

    # ---------- setting ----------

    def write(self, key, value):
        path = self.file(key)
        if not path:
            self.failed[key] = "the driver on this laptop doesn't offer this"
            return
        before = load_json(BEFORE)
        if key not in before.setdefault("values", {}):
            before["values"][key] = self.read(key)
            save_json(BEFORE, before)
        try:
            hardware.wr(path, value)
            got = self.read(key)
        except OSError as e:
            self.failed[key] = f"the laptop refused it ({e.strerror or e})"
            self.done[key] = None
            return
        self.failed.pop(key, None)
        if got != value:                                 # the firmware's own range for this mode
            self.failed[key] = f"the laptop made it {got} {LIMITS[key][3]}" if got is not None else ""
        self.done[key] = got

    def write_curve(self, curve):
        files = self.curve_files()
        if not files:
            self.failed["curve"] = self.no_curve()
            return
        before = load_json(BEFORE)
        if "curve" not in before:
            now = self.curve_now()                       # all zeros until something was written since the start
            before["curve"] = now if now and all(now) else list(NORMAL_CURVE)
            save_json(BEFORE, before)
        try:
            for f, level in zip(files, curve):
                hardware.wr(f, level * 255 // 10)
        except OSError as e:
            self.failed["curve"] = f"the laptop refused it ({e.strerror or e})"
            self.done["curve"] = None
            return
        self.done["curve"] = self.curve_now()
        if self.done["curve"] == list(curve):
            self.failed.pop("curve", None)
        else:
            self.failed["curve"] = "the fan controller didn't keep it"

    def order(self):
        """The short CPU limit first when it goes up, the long one first when they go down."""
        keys = list(self.set["values"])
        if "cpu_short" in keys and "cpu_long" in keys:
            now = self.read("cpu_long")
            rest = [k for k in keys if k not in ("cpu_short", "cpu_long")]
            down = now is not None and self.set["values"]["cpu_short"] < now
            keys = (["cpu_long", "cpu_short"] if down else ["cpu_short", "cpu_long"]) + rest
        return keys

    def step(self, now=None):
        """Every CHECK seconds while something is on"""
        asleep = hardware.time_asleep()
        if asleep - self.asleep > 1:                      # it slept: the controller may have forgotten everything
            self.done, self.clocks_done, self.awake = {}, False, 0
        self.asleep = asleep
        now = time.monotonic() if now is None else now
        awake = self.awake_now()
        self.awake = self.awake + 1 if awake else 0
        if not awake:
            self.clocks_done = False
        if (self.set["clocks_on"] or self.clear) and self.awake >= AWAKE and not self.clocks_done:
            self.start_clocks()
        if not self.set["on"]:
            return
        if self.hw.mode() != "custom":                   # leaving Custom, the firmware sets the new mode's own values
            if self.done or os.path.exists(BEFORE):
                self.forget()
            return
        early = self.look_at is not None and now >= self.look_at
        if self.done and (early or now - self.read_at >= AGAIN):
            self.read_at, self.look_at = now, None if early else self.look_at
            for key in [k for k, v in self.done.items() if v is not None]:
                if key == "curve":
                    if self.curve_now() != self.done[key]:
                        del self.done[key]
                elif (awake or not LIMITS[key][4]) and self.read(key) != self.done[key]:
                    del self.done[key]
        for key in self.order():
            if key not in self.done and (awake or not LIMITS[key][4]):
                self.write(key, self.set["values"][key])
        if self.set["curve"] and "curve" not in self.done and self.curve_files():
            self.write_curve(self.set["curve"])

    def mode_set(self):
        """The mode was just written: the firmware may have put its own limits back, even within Custom."""
        self.done = {}
        self.look_at = time.monotonic() + SETTLE
        if self.busy():
            self.step()

    def forget(self):
        self.done = {}
        self.failed = {}
        if os.path.exists(BEFORE):
            os.unlink(BEFORE)

    def restore(self, keys=None):
        """Lenovo's own values back, for all or some of the settings"""
        before = load_json(BEFORE)
        if self.hw.mode() == "custom":
            awake = self.awake_now()
            for key, v in before.get("values", {}).items():
                if (keys is None or key in keys) and v is not None and self.file(key) and (awake or not LIMITS[key][4]):
                    try:
                        hardware.wr(self.file(key), v)
                    except OSError as e:
                        self.log("couldn't put back", key, "-", e)
            if before.get("curve") and (keys is None or "curve" in keys):
                self.write_curve(before["curve"])
        if keys is None:
            self.forget()
        else:
            for key in keys:
                self.done.pop(key, None)
                self.failed.pop(key, None)

    def change(self, new):
        if not self.usable():
            raise Refused("this only works on a Legion with its driver loaded")
        new, old = check(new), self.set
        if new["curve"] and self.no_curve():
            if new["curve"] != old["curve"]:
                raise Refused(self.no_curve())
            new["curve"] = None                          # saved by an older version
        if new["clocks_on"]:
            new["stopped"] = False
        gone = [k for k in old["values"] if k not in new["values"]] + (["curve"] if old["curve"] and not new["curve"] else [])
        if old["on"] and not new["on"]:
            self.restore()
        elif old["on"] and gone:
            self.restore(gone)
        self.set = new
        self.save()
        for key in [k for k in self.done if (new["curve"] if k == "curve" else new["values"].get(k)) != (old["curve"] if k == "curve" else old["values"].get(k))]:
            del self.done[key]
        if (new["clocks"], new["clocks_on"]) != (old["clocks"], old["clocks_on"]):
            self.clocks_done = False
            self.clear = not new["clocks_on"]
            if self.awake_now():
                self.start_clocks()                      # asleep: at the next time it's awake
        self.step()

    # ---------- the RTX's clocks ----------

    def start_clocks(self):
        on = self.set["clocks_on"] and any(self.set["clocks"].values())
        if on:                                           # before the change, so a crash right away counts too
            os.makedirs(STATE, exist_ok=True)
            with open(GPU_MARK, "w") as f:
                f.write(boot())
                f.flush()
                os.fsync(f.fileno())
        else:
            self.unmark()
        self.clocks_done, self.clear = True, False
        try:
            self.hw.systemctl("start", "--no-block", GPU_UNIT)
        except Refused as e:
            self.log("the RTX's clocks:", e)

    def unmark(self):
        if os.path.exists(GPU_MARK):
            os.unlink(GPU_MARK)

    def stop(self):
        """The service ends normally: Lenovo's values come back, the overclock isn't suspected of anything."""
        if self.set["on"] and self.usable():
            self.restore()
        self.unmark()
