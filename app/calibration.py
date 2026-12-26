"""Battery calibration: one full charge, one long discharge and another full charge, so the battery's own meter finds its real top and
bottom again. Laptops only: without a built-in battery there's nothing here. No driver for these laptops can empty the battery while
it's plugged in, so you unplug and plug in when asked; computerctld (root) does the rest: it takes the charge limit off, runs the
battery down with a controlled load (Load, unless that's switched off), watches the percentage and puts the limit back. Where it is lives in a file, so sleep, a restart or an empty battery only pauses it.

The session service (Reminder) reads what computerctld writes to /run, shows it as a notice and keeps the laptop from sleeping
by itself while the battery empties. Closing the lid or choosing Sleep still works: awake in a bag it would get hot."""
import json, os, re, shutil, subprocess, sys, time
import info

STATE = os.environ.get("COMPUTER_MANAGER_STATE", "/var/lib/computer-manager") + "/battery-calibration.json"
SAY = os.environ.get("COMPUTER_MANAGER_RUN", "/run/computer-manager") + "/battery-calibration"
CHECK = 10                       # seconds
EMPTY = 6                        # %: low enough for the meter, and above 5%, where KDE hibernates or shuts down by itself
FULL = 99                        # %: some batteries never say 100
NEARLY, STUCK = 90, 600          # some stop a little earlier: full if nothing has charged for this many seconds
TRACE, TRACE_MAX = 60, 600       # the graph: seconds between points; with more points than that, every second one goes
PATIENCE = 3 * 86400             # then the charge limit goes back on by itself
HOURS = 3.5                      # how long running down from full should take: faster is hotter and gives the meter a worse reading
WARM, HOT = 72, 80               # °C, processor: no more load above the first, less of it above the second
STEPS = ("charge", "unplug", "drain", "plug", "recharge")


def load(path):
    try:
        with open(path) as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(data, f)
    os.chmod(path + ".tmp", 0o644)                   # the session reads it
    os.replace(path + ".tmp", path)


class Load:
    """Processes that only use up power, as many as it takes to empty the battery in HOURS. Linux runs them only when nothing else wants
    the processor (SCHED_IDLE), so the laptop stays usable, and what you do yourself counts too: then fewer of them run."""
    WORK = "import os\ntry: os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))\nexcept OSError: os.nice(19)\np = os.getppid()\nwhile os.getppid() == p:\n for i in range(3000000): pass"

    def __init__(self):
        self.running, self.cores = [], os.cpu_count() or 1

    def adjust(self, watts, target, temp):
        n = len(self.running)
        most = self.cores if watts and temp is not None else max(1, self.cores // 4)      # flying blind: gently
        if temp is not None and temp >= HOT:
            n -= max(1, n // 4)
        elif watts and watts > target * 1.1:
            n -= 1
        elif temp is not None and temp >= WARM:
            pass
        elif not watts or watts < target * 0.9:
            n += 2 if watts and watts < target * 0.6 else 1
        self.set(max(0, min(n, most)))

    def set(self, n):
        self.running = [p for p in self.running if p.poll() is None]
        while len(self.running) < n:
            self.running.append(subprocess.Popen([sys.executable, "-I", "-c", self.WORK], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        for p in self.running[n:]:
            p.kill()
            p.wait()
        self.running = self.running[:n]


class Calibrator:
    def __init__(self, laptop, refused, log):
        self.hw, self.Refused, self.log = laptop, refused, log
        self.s = load(STATE)
        if self.s.get("step") not in STEPS:
            self.s.pop("step", None)
        self.still = None                            # since when nothing has charged
        self.load = Load()
        if self.running():
            self.tell()

    def running(self):
        return "step" in self.s

    def battery(self):
        """(percent, on the charger, state), or None without a battery"""
        b = self.hw.battery()
        if b["percent"] is None:
            return None
        return b["percent"], b["state"] != "Discharging" if b["charger"] is None else b["charger"], b["state"]

    def status(self):
        """None on a computer without a battery: then nothing about it is shown"""
        b = self.battery()
        if not b:
            return None
        out = {"running": self.running(), "steps": list(STEPS), "last": self.s.get("last"), "auto": self.auto()}
        if self.running():
            title, text = self.words(*b)
            t = self.s.get("trace") or {}
            out.update(trace=t.get("points", []), every=t.get("every", TRACE), step=self.s["step"], title=title, text=text, started=self.s["started"])
        return out

    # ---------- start and stop ----------

    def start(self):
        if not self.battery():
            raise self.Refused("this computer has no battery")
        if self.running():
            raise self.Refused("the battery is already being calibrated")
        limit = self.hw.switch("charge_limit")
        self.s = {"last": self.s.get("last"), "auto": self.auto(), "step": "charge", "started": time.time(), "limit": bool(limit["on"]), "before": self.hw.battery()["health"]}
        self.still = None
        save(STATE, self.s)                          # first, so the limit always comes back
        try:
            self.limit_off()
        except self.Refused:
            self.end()
            raise
        self.log("battery calibration started" + ("; charge limit off meanwhile" if self.s["limit"] else ""))
        self.step()

    def stop(self):
        if not self.running():
            raise self.Refused("the battery isn't being calibrated")
        self.end()
        self.log("battery calibration stopped")

    def auto(self):
        return self.s.get("auto") is not False       # on unless switched off

    def set_auto(self, on):
        if not self.battery():
            raise self.Refused("this computer has no battery")
        self.s["auto"] = on
        save(STATE, self.s)
        if self.running():
            self.step()

    def run_down(self, on):
        """The load, only while the battery empties"""
        if not (on and self.auto()):
            return self.load.set(0)
        b = info.battery() or {}
        try:
            temp = self.hw.sensors(self.hw.rtx())["cpu_temp"]
        except (OSError, KeyError):
            temp = None
        self.load.adjust(b.get("watts"), (b.get("design") or b.get("full") or 50) / HOURS, temp)

    def limit_off(self):
        if self.hw.switch("charge_limit")["on"]:
            self.hw.set_switch("charge_limit", False)

    def end(self, last=None, say=None):
        back = self.s.get("limit")
        self.load.set(0)
        self.s = {"last": last or self.s.get("last"), "auto": self.auto(), **({"put_back": True} if back else {})}
        save(STATE, self.s)
        self.put_back()
        if say:
            save(SAY, dict(say, at=time.time()))
        elif os.path.exists(SAY):
            os.unlink(SAY)

    def put_back(self):
        if self.s.get("put_back"):
            try:
                self.hw.set_switch("charge_limit", True)
            except self.Refused as e:                # tried again at the next look
                self.log("couldn't switch the charge limit back on yet:", e)
                return
            del self.s["put_back"]
            save(STATE, self.s)

    def busy(self):
        return self.running() or bool(self.s.get("put_back"))

    # ---------- every CHECK seconds ----------

    def full(self, percent, charger, state):
        if percent >= FULL or (state == "Full" and percent >= NEARLY):
            return True
        if not charger or state == "Charging" or percent < NEARLY:
            self.still = None
            return False
        self.still = self.still or time.monotonic()
        return time.monotonic() - self.still >= STUCK

    def step(self):
        self.put_back()
        b = self.battery()
        if not self.running() or not b:              # right after starting, the battery may not be there yet
            return self.load.set(0)
        percent, charger, state = b
        if not 0 <= time.time() - self.s["started"] < PATIENCE:
            self.log("battery calibration gave up: it wasn't finished in time")
            return self.end(say={"title": "Battery calibration stopped", "text": "It wasn't finished within three days, so your charging settings are back as they were."})
        step = self.s["step"]
        if step in ("charge", "recharge"):
            self.limit_off()                         # something may have switched it on again
            if self.full(percent, charger, state):
                if step == "recharge":
                    return self.finish()
                step = "unplug"
        if step == "unplug" and not charger:
            step = "drain"
        if step == "drain" and percent <= EMPTY:
            step = "plug"
        if step == "plug" and charger:
            step = "recharge"
        if step != self.s["step"]:
            self.log(f"battery calibration: {step} at {percent}%")
            self.s["step"], self.still = step, None
            save(STATE, self.s)
        self.record(percent)
        self.run_down(step == "drain" and not charger)
        self.tell()

    def record(self, percent):
        """One point a minute: [%, watts, minutes since the start]. The meter's own fractions make a smoother line than whole percents."""
        b = info.battery() or {}
        t = self.s.setdefault("trace", {"every": TRACE, "at": 0, "points": []})
        if 0 <= time.time() - t["at"] < t["every"]:
            return
        fine = b.get("percent")
        t["points"].append([fine if fine is not None and abs(fine - percent) < 3 else percent, b.get("watts"), round((time.time() - self.s["started"]) / 60)])
        t["at"] = time.time()
        if len(t["points"]) > TRACE_MAX:
            t["points"], t["every"] = t["points"][::2], t["every"] * 2
        save(STATE, self.s)

    def finish(self):
        after = self.hw.battery()["health"]
        before = self.s.get("before")
        self.log(f"battery calibration done; capacity {before}% -> {after}% of new")
        words = "The percentage can be trusted again."
        if before and after:
            words += f" The battery now reports {after}% of its capacity when new" + (f" (it said {before}% before)." if before != after else ", the same as before.")
        self.end({"when": time.time(), "before": before, "after": after}, {"title": "Battery calibration is done", "text": words})

    # ---------- what to do now ----------

    def words(self, percent, charger, state):
        step = self.s["step"]
        if step == "charge":
            if not charger:
                return "Plug in the charger", f"The battery has to be full first. It's at {percent}%."
            return "Charging to 100%", f"At {percent}%. Leave the charger in; you'll get a notice when it's time to unplug it."
        if step == "unplug":
            return "Unplug the charger now", "The battery is full. " + ("Then it runs down by itself; stay near enough to plug it in at the end." if self.auto()
                                                                        else "Use the laptop as usual until it's nearly empty.")
        if step == "drain":
            if charger:
                return "Unplug the charger again", f"The battery has to go down to {EMPTY}% without a break. It's at {percent}%."
            if self.auto():
                return f"Running down to {EMPTY}%", (f"At {percent}%{self.left(percent)}. This happens by itself, so the fans may be louder; you can use the laptop meanwhile. "
                                                     "Keep the lid open, and save your work now and then. You'll get a notice when it's time to plug it in.")
            return f"Running down to {EMPTY}%", f"At {percent}%. Use the laptop as usual, and save your work now and then. You'll get a notice when it's time to plug it in."
        if step == "plug":
            return "Plug in the charger now", f"The battery is at {percent}%. Save your work and plug it in right away."
        if not charger:
            return "Plug the charger back in", f"The battery has to be full again before you unplug it. It's at {percent}%."
        return "Charging to 100% again", f"At {percent}%. Leave the charger in until it's full; you can keep using the laptop."

    @staticmethod
    def left(percent):
        """", about 2 h 10 min to go", from what the battery gives right now"""
        minutes = (info.battery() or {}).get("minutes")
        if not minutes or percent <= EMPTY:
            return ""
        m = max(5, round(minutes * (percent - EMPTY) / percent / 5) * 5)
        return ", about " + (f"{m // 60} h " if m >= 60 else "") + (f"{m % 60} min " if m % 60 else "") + "to go"

    def tell(self):
        b = self.battery()
        if not b:
            return
        title, text = self.words(*b)
        now = {"title": title, "text": text, "step": self.s["step"], "awake": self.s["step"] == "drain" and not b[1],
               "urgent": title.startswith(("Plug", "Unplug"))}
        if load(SAY) != now:
            save(SAY, now)


class Reminder:
    """In your session: shows each new step once, and holds off automatic sleep while the battery empties"""
    def __init__(self, log):
        self.log, self.shown, self.note, self.awake = log, None, "0", None

    def step(self):
        now = load(SAY)
        if now.get("title") != self.shown:
            self.shown = now.get("title")
            if self.shown and not (now.get("at") and time.time() - now["at"] > 86400):
                self.notify(now)
        self.keep_awake(bool(now.get("awake")))

    def notify(self, now):
        level = 2 if now.get("urgent") else 1        # 2 stays on the screen until it's closed
        try:
            r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
                                "--method", "org.freedesktop.Notifications.Notify", "Computer Manager", self.note, "battery", now["title"], now.get("text", ""),
                                "[]", "{'urgency': <byte %d>}" % level, "0" if level == 2 else "15000"], capture_output=True, text=True, timeout=10)
            m = re.search(r"uint32 (\d+)", r.stdout)
            self.note = m[1] if m else "0"           # the next one takes its place
        except (OSError, subprocess.TimeoutExpired) as e:
            self.log("couldn't show a notice:", e)

    def keep_awake(self, on):
        if self.awake and self.awake.poll() is not None:
            self.awake = None
        if on and not self.awake:
            cmd = ["kde-inhibit", "--power"] if shutil.which("kde-inhibit") else ["systemd-inhibit", "--what=idle", "--who=Computer Manager", "--why=Battery calibration"]
            try:                                     # `cat` ends with this program, so sleep never stays blocked
                self.awake = subprocess.Popen([*cmd, "cat"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as e:
                self.log("can't hold off sleep:", e)
        elif not on and self.awake:
            self.awake.stdin.close()
            try:
                self.awake.wait(3)
            except subprocess.TimeoutExpired:
                self.awake.kill()
                self.awake.wait()
            self.awake = None
