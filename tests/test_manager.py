"""Computer Manager against a simulated laptop: a sysfs folder whose driver files behave like the 16IRX8H's (BIOS
KWCN): full-speed fans refused outside Custom mode. The service runs for real, over its socket. No root, no laptop."""
import contextlib, importlib.machinery, importlib.util, io, json, lzma, math, os, shutil, subprocess, struct, sys, tempfile, threading, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "app")
TMP = tempfile.mkdtemp(prefix="legion-test-")
os.environ.update(COMPUTER_MANAGER_SYS=f"{TMP}/sys", COMPUTER_MANAGER_RUN=f"{TMP}/run", COMPUTER_MANAGER_LIB=APP,
                  COMPUTER_MANAGER_ROOT=f"{TMP}/root", COMPUTER_MANAGER_STATE=f"{TMP}/state",
                  COMPUTER_MANAGER_HOME=f"{TMP}/home", COMPUTER_MANAGER_DEV=f"{TMP}/dev", XDG_RUNTIME_DIR=f"{TMP}/run", COMPUTER_MANAGER_EVENTS=f"{TMP}/run/legion-system", COMPUTER_MANAGER_PROC=f"{TMP}/proc", COMPUTER_MANAGER_SYSTEMCTL=f"{TMP}/systemctl")
sys.path.insert(0, APP)
sys.dont_write_bytecode = True
import hw


def script(name):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(APP, name))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


daemon, cli, jobs, light = script("computerctld"), script("computerctl"), script("computer-manager-job"), script("legion/keyboard-light")
agent = script("computer-manager-session")
OLD_SCRIPTS = os.path.join(HERE, "old")                 # the owner's shell scripts that power.py replaced
import automation, calibration, lighting, power, session, tuning
SYS = f"{TMP}/sys"
LEGION, IDEAPAD = f"{SYS}/bus/platform/devices/PNP0C09:00", f"{SYS}/bus/platform/devices/VPC2004:00"
GPU = f"{SYS}/bus/pci/devices/0000:01:00.0"
real_wr = hw.wr


def put(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:              # never half-written: some tests write from a second thread
        f.write(f"{value}\n")
    if os.path.exists(path):
        shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)


def get(path):
    with open(path) as f:
        return f.read().strip()


def firmware(path, value):
    """What the driver and firmware do with a write."""
    name = os.path.basename(path)
    if name == "fan_fullspeed" and int(value) and get(f"{LEGION}/powermode") != "255":
        raise OSError(16, "Device or resource busy")
    real_wr(path, value)
    if name == "powermode" and int(value) != 255:
        put(f"{LEGION}/fan_fullspeed", 0)
    if name == "rapidcharge" and int(value):
        put(f"{LEGION}/battery_conservation", 0)


class Base(unittest.TestCase):
    def setUp(self):
        for d in ("sys", "run", "root", "state", "home"):
            shutil.rmtree(f"{TMP}/{d}", ignore_errors=True)
        for n, v in dict(powermode=2, fan_fullspeed=0, fan_unlock=0, battery_conservation=1, rapidcharge=0, overdrive=1,
                         winkey=1, touchpad=1, gsync=1, igpumode=0, notify_dgpu="").items():
            put(f"{LEGION}/{n}", v)
        for n, v in dict(fn_lock=0, usb_charging=1, conservation_mode=1).items():
            put(f"{IDEAPAD}/{n}", v)
        put(f"{SYS}/firmware/acpi/platform_profile", "balanced")
        put(f"{SYS}/firmware/acpi/platform_profile_choices", "low-power balanced performance custom")
        for n, v in {"vendor": "0x10de", "class": "0x030000", "power/runtime_status": "suspended", "config": "x"}.items():
            put(f"{GPU}/{n}", v)
        h = f"{SYS}/class/hwmon/hwmon5"
        for n, v in dict(name="legion_hwmon", temp1_label="CPU Temperature", temp1_input=51000, temp2_label="GPU Temperature",
                         temp2_input=44000, fan1_label="Fan 1", fan1_input=1900, fan2_label="Fan 2", fan2_input=2000).items():
            put(f"{h}/{n}", v)
        for n, v in dict(type="Battery", capacity=79, status="Not charging", power_now=0, energy_full=90, energy_full_design=100).items():
            put(f"{SYS}/class/power_supply/BAT0/{n}", v)
        put(f"{SYS}/class/power_supply/ACAD/type", "Mains"); put(f"{SYS}/class/power_supply/ACAD/online", 1)
        put(f"{SYS}/class/dmi/id/product_version", "Legion Pro 7 16IRX8H")
        hw.wr = daemon.wr = firmware
        self.reads = []
        self.real_rd = hw.rd
        hw.rd = lambda p: (self.reads.append(p), self.real_rd(p))[1]
        self.s = daemon.Service()

    def tearDown(self):
        hw.rd, hw.wr, daemon.wr = self.real_rd, real_wr, real_wr

    def set(self, key, value):
        return self.s.answer(json.dumps({"cmd": "set", "key": key, "value": value}))

    def ok(self, key, value):
        self.assertEqual(self.set(key, value), {"ok": True})


class AnyComputer(unittest.TestCase):
    """What different makers really leave in their BIOS, roughly"""
    def setUp(self):
        shutil.rmtree(f"{TMP}/sys", ignore_errors=True)

    def box(self, chassis, battery=None, scope=None, **dmi):
        self.setUp()
        for k, v in dict(dmi, chassis_type=chassis).items(): put(f"{SYS}/class/dmi/id/{k}", v)
        if battery:
            put(f"{SYS}/class/power_supply/{battery}/type", "Battery"); put(f"{SYS}/class/power_supply/{battery}/capacity", 50)
            if scope: put(f"{SYS}/class/power_supply/{battery}/scope", scope)
        m = hw.Laptop().model()
        return m["name"], m["kind"]

    def test_names_and_kinds(self):
        b = self.box
        self.assertEqual(b(10, "BAT0", sys_vendor="LENOVO", product_name="83HD", product_version="Lenovo V14 G5 IRL"), ("Lenovo V14 G5 IRL", "laptop"))
        self.assertEqual(b(10, "BAT1", sys_vendor="HP", product_name="HP Laptop 17-cn0xxx", product_version="Type1ProductConfigId"), ("HP Laptop 17-cn0xxx", "laptop"))
        self.assertEqual(b(10, "BAT0", sys_vendor="Dell Inc.", product_name="XPS 13 9310", product_version=""), ("Dell XPS 13 9310", "laptop"))
        self.assertEqual(b(10, "CMB0", sys_vendor="FUJITSU CLIENT COMPUTING LIMITED", product_name="LIFEBOOK U7411"), ("Fujitsu LIFEBOOK U7411", "laptop"))
        self.assertEqual(b(10, "BATT", sys_vendor="ASUSTeK COMPUTER INC.", product_name="ROG Zephyrus G14 GA401IV", product_version="1.0"), ("ASUS ROG Zephyrus G14 GA401IV", "laptop"))
        self.assertEqual(b(3, sys_vendor="Dell Inc.", product_name="OptiPlex 7050"), ("Dell OptiPlex 7050", "desktop"))
        self.assertEqual(b(3, sys_vendor="Gigabyte Technology Co., Ltd.", product_name="A520I AC", product_version="-CF", board_vendor="Gigabyte Technology Co., Ltd.", board_name="A520I AC"), ("Gigabyte A520I AC", "desktop"))
        self.assertEqual(b(3, sys_vendor="To Be Filled By O.E.M.", product_name="To Be Filled By O.E.M.", board_vendor="ASRock", board_name="B550M-ITX/ac"), ("ASRock B550M-ITX/ac", "desktop"))
        self.assertEqual(b(3, sys_vendor="System manufacturer", product_name="System Product Name", product_version="System Version", board_vendor="ASUSTeK COMPUTER INC.", board_name="PRIME B450M-A"), ("ASUS PRIME B450M-A", "desktop"))
        self.assertEqual(b(1, sys_vendor="Default string", product_name="Default string"), ("This computer", "desktop"))
        self.assertEqual(b(10, sys_vendor="Acme Widgets Inc.", product_name="Book 3"), ("Acme Widgets Book 3", "laptop"))              # its battery is out
        self.assertEqual(b(3, "macsmc-battery", sys_vendor="Apple Inc.", product_name="Thing"), ("Apple Thing", "laptop"))              # a battery beats a wrong label

    def test_other_batteries_dont_make_a_laptop(self):
        self.assertEqual(self.box(3, "hidpp_battery_0", "Device", product_name="Box")[1], "desktop")
        self.assertEqual(self.box(3, "ps-controller-battery-aa", "Device", product_name="Box")[1], "desktop")
        self.box(3); real = f"{SYS}/devices/pci0000:00/usb1/1-2/0003:046D/power_supply/keyboard"
        put(f"{real}/type", "Battery"); os.makedirs(f"{SYS}/class/power_supply"); os.symlink(real, f"{SYS}/class/power_supply/keyboard")      # old driver, no scope
        self.assertEqual(hw.Laptop().kind(), "desktop")
        put(f"{SYS}/class/power_supply/BAT0/type", "Battery"); put(f"{SYS}/class/power_supply/BAT0/present", 0)
        self.assertEqual((hw.Laptop().kind(), hw.Laptop().battery()["percent"]), ("desktop", None))

    def test_the_battery_everywhere(self):
        import info
        self.box(10, "CMB0"); b = f"{SYS}/class/power_supply/CMB0"
        for n, v in dict(status="Discharging", energy_now=20000000, energy_full=40000000, energy_full_design=50000000).items(): put(f"{b}/{n}", v)
        self.assertEqual((hw.Laptop().battery()["percent"], hw.Laptop().battery()["health"], info.battery()["percent"]), (50, 80, 50.0))

    def test_guides_go_by_model(self):
        from checkup import machine
        real = machine.cpu_model
        def who(cpu, **dmi):
            self.box(10, **dmi); machine.cpu_model = lambda: cpu
            m = machine.detect(); return m.id, m.maybe
        try:
            self.assertEqual(who("Intel(R) Core(TM) i9-13900HX", sys_vendor="LENOVO", product_name="82WQ", product_version="Legion Pro 7 16IRX8H"), ("legion-i9", ""))
            self.assertEqual(who("Intel(R) Core(TM) i9-14900HX", sys_vendor="ASUSTeK COMPUTER INC.", product_name="ROG Strix"), ("unknown", "legion-i9"))
            self.assertEqual(who("Intel(R) Core(TM) Ultra 9 275HX", sys_vendor="LENOVO", product_name="83EY", product_version="Legion 9 18IAX10"), ("legion-9i", ""))
            self.assertEqual(who("AMD Ryzen 7", sys_vendor="LENOVO", product_name="82JQ", product_version="Legion 5 15ACH6H"), ("unknown", ""))
            self.assertEqual(who("13th Gen Intel(R) Core(TM) i7-13620H", sys_vendor="LENOVO", product_name="83HD", product_version="Lenovo V14 G5 IRL"), ("lenovo-i7", ""))
            self.assertEqual(who("Intel(R) Core(TM) i7-10750H", sys_vendor="Micro-Star International Co., Ltd.", product_name="GF75 Thin 10SCXR"), ("msi-gf75", ""))
            self.assertEqual(who("Intel(R) Celeron(R) N4120 CPU", sys_vendor="HP", product_name="HP Laptop 17-cn0xxx"), ("hp-17", ""))
            self.assertEqual(who("AMD Ryzen 5 4600G", sys_vendor="Gigabyte Technology Co., Ltd.", product_name="A520I AC", board_name="A520I AC"), ("desktop-4600g", ""))
            self.assertEqual(who("AMD Ryzen 7 5700G", sys_vendor="To Be Filled By O.E.M.", board_vendor="ASRock", board_name="B550M-ITX/ac"), ("office-5700g", ""))
            self.assertEqual(who("AMD Ryzen 7 5700G", board_vendor="ASRock", board_name="B450 Pro4"), ("unknown", "office-5700g"))
            m = machine.detect(); self.assertEqual((m.display, m.kind), ("ASRock B450 Pro4", "laptop")); self.assertEqual(m.checks, ["updates", "reboot", "dns"])
        finally:
            machine.cpu_model = real


class Calibration(Base):
    def at(self, percent, charger, state=None):
        b = f"{SYS}/class/power_supply"
        put(f"{b}/BAT0/capacity", percent); put(f"{b}/ACAD/online", int(charger)); put(f"{b}/BAT0/status", state or ("Charging" if charger else "Discharging"))
        self.s.calibrator.step()
        c = self.s.status()["calibration"]
        return c.get("step"), c.get("title")

    def limit(self):
        return self.s.hw.switch("charge_limit")["on"]

    def tearDown(self):
        self.s.calibrator.load.set(0)
        super().tearDown()

    def test_runs_down_by_itself(self):
        b = f"{SYS}/class/power_supply/BAT0"
        for n, v in dict(energy_now=90e6, energy_full=90e6, energy_full_design=100e6, power_now=12e6).items(): put(f"{b}/{n}", int(v))
        load = self.s.calibrator.load; load.cores = 12
        n = lambda: len(load.running)
        temp = lambda c: put(f"{SYS}/class/hwmon/hwmon5/temp1_input", c * 1000)
        self.ok("calibration", True); self.at(100, True, "Full"); self.assertEqual(n(), 0)              # never on the charger
        self.at(99, False); self.assertEqual(n(), 2); self.at(98, False); self.assertEqual(n(), 4)       # far from the 28.6 W it aims for
        put(f"{b}/power_now", 20000000); self.at(97, False); self.assertEqual(n(), 5)
        put(f"{b}/power_now", 28000000); self.at(96, False); self.assertEqual(n(), 5)
        put(f"{b}/power_now", 45000000); self.at(95, False); self.assertEqual(n(), 4)                    # you're using it yourself
        put(f"{b}/power_now", 20000000); temp(74); self.at(94, False); self.assertEqual(n(), 4)
        temp(85); self.at(93, False); self.assertEqual(n(), 3); temp(50)
        self.assertIn("to go", self.s.status()["calibration"]["text"])
        self.at(92, True); self.assertEqual(n(), 0)                                                      # plugged in too early
        self.at(91, False); self.assertGreater(n(), 0)
        self.ok("calibration_auto", False); self.assertEqual(n(), 0); self.at(90, False); self.assertEqual(n(), 0)
        self.ok("calibration_auto", True); self.assertGreater(n(), 0)
        self.at(6, False); self.assertEqual(n(), 0)
        self.at(20, True); self.at(50, False); self.assertEqual(n(), 0)                                  # unplugged while charging again
        self.ok("calibration", False); self.assertTrue(self.s.status()["calibration"]["auto"])
        self.ok("calibration", True); self.at(100, True, "Full"); self.at(99, False); self.assertGreater(n(), 0)
        self.ok("calibration", False); self.assertEqual(n(), 0)

    def test_the_graph(self):
        self.ok("calibration", True); c = self.s.calibrator
        for i in range(5):
            c.s["trace"]["at"] -= 60; self.at(80 + i, True)
            self.at(80 + i, True)                                                                       # too soon for another point
        points = self.s.status()["calibration"]["trace"]
        self.assertEqual([p[0] for p in points], [79, 80, 81, 82, 83, 84])
        c.s["trace"]["points"] = [[50, 1, i] for i in range(calibration.TRACE_MAX)]; c.s["trace"]["at"] = 0; self.at(85, True)
        t = c.s["trace"]; self.assertEqual((t["every"], len(t["points"]), t["points"][-1][0]), (120, 301, 85))

    def test_cpustat(self):
        import cpustat
        b = f"{SYS}/class/power_supply/BAT0"
        for n, v in dict(energy_now=65160000, energy_full=90000000, power_now=28400000, status="Discharging").items(): put(f"{b}/{n}", v)
        for i, v in enumerate((900000, 2500000, 5100000)): put(f"{SYS}/devices/system/cpu/cpu{i * 5}/cpufreq/scaling_cur_freq", v)
        count = f"{SYS}/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count"; put(count, 40)
        view = cpustat.View(lambda q: self.s.answer(json.dumps(q))); view.lines(); put(count, 43)
        text = "\n".join(view.lines())
        for part in ("CPU       51 °C", "1900 rpm, 2000 rpm", "average 2833 MHz, lowest 900, highest 5100", "   900  2500  5100", "43 since startup (+3", "72.4%", "65.16 of 90.0 Wh", "28.4 W out", "2 h 18 min until empty"):
            self.assertIn(part, text)
        self.assertNotIn("Calibration", text)
        self.ok("calibration", True); self.at(100, True, "Full"); self.at(72, False); text = "\n".join(view.lines())
        self.assertIn("step 3 of 5: Running down to 6%", text); self.assertIn("until 6%", text)
        shutil.rmtree(b); self.assertNotIn("Battery", "\n".join(cpustat.View(lambda q: {}).lines()))

    def test_load_without_readings_stays_small(self):
        load = calibration.Load(); load.cores = 16
        for _ in range(9): load.adjust(None, 25, None)
        self.assertEqual(len(load.running), 4); load.set(0)

    def test_the_load_works_and_never_outlives_the_service(self):
        code = f"import sys, time; sys.path.insert(0, {APP!r}); import calibration as c; l = c.Load(); l.set(1); time.sleep(1.5); print(l.running[0].pid, flush=True); time.sleep(30)"
        p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        pid = int(p.stdout.readline())
        f = get(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()
        self.assertGreater(int(f[11]), 30)                                                              # it did use the processor
        self.assertEqual(os.sched_getscheduler(pid), os.SCHED_IDLE)
        p.kill(); p.wait(); p.stdout.close(); time.sleep(1.5)
        self.assertFalse(os.path.exists(f"/proc/{pid}/stat") and get(f"/proc/{pid}/stat").rsplit(")", 1)[1].split()[0] != "Z")

    def test_the_whole_thing(self):
        self.assertEqual(self.s.status()["calibration"], {"running": False, "steps": list(calibration.STEPS), "last": None, "auto": True})
        self.ok("calibration", True)
        self.assertFalse(self.limit()); self.assertFalse(self.set("calibration", True)["ok"])
        self.assertIn("stop that first", self.set("charge_limit", True)["error"]); self.assertFalse(self.set("rapid_charge", True)["ok"])
        self.assertEqual(self.at(85, False), ("charge", "Plug in the charger"))
        self.assertEqual(self.at(98, True), ("charge", "Charging to 100%"))
        put(f"{LEGION}/battery_conservation", 1); self.at(98, True); self.assertFalse(self.limit())       # something switched it on
        self.assertEqual(self.at(100, True, "Full"), ("unplug", "Unplug the charger now"))
        self.assertFalse(calibration.load(calibration.SAY)["awake"])
        self.assertEqual(self.at(99, False), ("drain", "Running down to 6%")); self.assertTrue(calibration.load(calibration.SAY)["awake"])
        self.s.calibrator.load.set(0); self.s = daemon.Service()                                          # a restart in between
        self.assertEqual(self.at(40, True), ("drain", "Unplug the charger again")); self.assertFalse(calibration.load(calibration.SAY)["awake"])
        self.assertEqual(self.at(7, False)[0], "drain")
        self.assertEqual(self.at(6, False), ("plug", "Plug in the charger now")); self.assertFalse(calibration.load(calibration.SAY)["awake"])
        self.assertEqual(self.at(3, False)[0], "plug")
        self.assertEqual(self.at(35, True), ("recharge", "Charging to 100% again"))                       # switched off, plugged in, started again
        self.assertEqual(self.at(60, False), ("recharge", "Plug the charger back in"))
        self.assertFalse(self.limit()); put(f"{SYS}/class/power_supply/BAT0/energy_full", 88)
        self.assertEqual(self.at(100, True, "Full"), (None, None))
        self.assertTrue(self.limit()); self.assertFalse(self.s.calibrator.busy())
        last = self.s.status()["calibration"]["last"]; self.assertEqual((last["before"], last["after"]), (90, 88))
        self.assertIn("88% of its capacity when new (it said 90% before)", calibration.load(calibration.SAY)["text"])
        self.ok("charge_limit", False)

    def test_stop_puts_the_limit_back_only_if_it_was_on(self):
        self.ok("calibration", True); self.ok("calibration", False)
        self.assertTrue(self.limit()); self.assertFalse(os.path.exists(calibration.SAY))
        self.ok("charge_limit", False); self.ok("calibration", True); self.ok("calibration", False)
        self.assertFalse(self.limit()); self.assertFalse(self.set("calibration", False)["ok"])

    def test_a_limit_that_wont_go_back_is_tried_again(self):
        self.ok("calibration", True)
        real = hw.wr
        def stuck(path, value):
            raise OSError(16, "Device or resource busy")
        hw.wr = stuck; self.ok("calibration", False); hw.wr = real
        self.assertFalse(self.limit()); self.assertTrue(self.s.calibrator.busy())
        self.s = daemon.Service(); self.s.calibrator.step()
        self.assertTrue(self.limit()); self.assertFalse(self.s.calibrator.busy())

    def test_full_without_saying_so(self):
        self.ok("calibration", True)
        self.assertEqual(self.at(95, True, "Not charging")[0], "charge")
        self.s.calibrator.still -= calibration.STUCK
        self.assertEqual(self.at(95, True, "Not charging")[0], "unplug")

    def test_gives_up_after_three_days(self):
        self.ok("calibration", True); self.s.calibrator.s["started"] -= calibration.PATIENCE
        self.assertEqual(self.at(50, False), (None, None)); self.assertTrue(self.limit())
        self.assertIn("three days", calibration.load(calibration.SAY)["text"])

    def test_no_battery_no_calibration(self):
        shutil.rmtree(f"{SYS}/class/power_supply/BAT0")
        put(f"{SYS}/class/power_supply/hidpp_battery_0/type", "Battery"); put(f"{SYS}/class/power_supply/hidpp_battery_0/capacity", 80)      # a mouse
        self.assertIsNone(self.s.status()["calibration"])
        self.assertEqual(self.set("calibration", True), {"ok": False, "error": "this computer has no battery"}); self.assertTrue(self.limit())

    def test_notices(self):
        """Each step once, and awake only while it runs down"""
        b = f"{TMP}/bin"; shutil.rmtree(b, ignore_errors=True)
        for n, text in {"gdbus": f'printf "%s|" "$@" >> {TMP}/notes; echo >> {TMP}/notes; echo "(uint32 7,)"', "kde-inhibit": f'echo awake >> {TMP}/awake; shift; exec "$@"'}.items():
            put(f"{b}/{n}", "#!/bin/sh\n" + text); os.chmod(f"{b}/{n}", 0o755)
        for f in ("notes", "awake"):
            if os.path.exists(f"{TMP}/{f}"): os.unlink(f"{TMP}/{f}")
        path, os.environ["PATH"] = os.environ["PATH"], f"{b}:{os.environ['PATH']}"
        try:
            r = calibration.Reminder(lambda *a: None); r.step(); self.assertFalse(os.path.exists(f"{TMP}/notes"))
            self.ok("calibration", True); self.at(100, True, "Full"); r.step(); r.step()
            self.at(98, False); r.step(); self.at(97, False); r.step(); self.assertIsNotNone(r.awake)
            self.at(6, False); r.step(); self.assertIsNone(r.awake)
        finally:
            os.environ["PATH"] = path
        notes = get(f"{TMP}/notes").splitlines()
        self.assertEqual([[t for t in ("Unplug the charger now", "Running down", "Plug in the charger now") if t in n] for n in notes], [["Unplug the charger now"], ["Running down"], ["Plug in the charger now"]])
        self.assertIn("|7|battery|", notes[1]); self.assertIn("<byte 2>", notes[2]); self.assertEqual(get(f"{TMP}/awake"), "awake")


class Settings(Base):
    def test_status(self):
        st = self.s.status()
        self.assertEqual((st["mode"], st["rtx"], st["graphics"]["mode"]), ("balanced", "suspended", "hybrid"))
        self.assertEqual({k: v["on"] for k, v in st["switches"].items()},
                         dict(charge_limit=True, rapid_charge=False, overdrive=True, fn_lock=False, win_lock=False,
                              touchpad=True, usb_charging=True, fan_full=False, power_limits=None, legion_power=True, camera=True, rtx_audio=True, keyboard_filter=False, fn_left=None))
        self.assertEqual(st["battery"], dict(percent=79, state="Not charging", charger=True, watts=0.0, health=90))
        self.assertEqual((st["sensors"]["cpu_temp"], [f["rpm"] for f in st["sensors"]["fans"]]), (51, [1900, 2000]))

    def test_every_switch_both_ways(self):
        for key in hw.SWITCHES:
            for on in (True, False, True):
                self.ok(key, on)
                self.assertIs(self.s.hw.switch(key)["on"], on, key)

    def test_windows_key_is_inverted(self):
        self.ok("win_lock", True)
        self.assertEqual(get(f"{LEGION}/winkey"), "0")

    def test_charge_limit_and_rapid_charge_exclude_each_other(self):
        self.ok("rapid_charge", True)
        self.assertFalse(self.s.hw.switch("charge_limit")["on"])
        self.ok("charge_limit", True)
        self.assertFalse(self.s.hw.switch("rapid_charge")["on"])

    def test_modes(self):
        for m, n in (("quiet", "1"), ("performance", "3"), ("custom", "255"), ("balanced", "2")):
            self.ok("mode", m)
            self.assertEqual(get(f"{LEGION}/powermode"), n)
        self.assertFalse(self.set("mode", "extreme")["ok"])

    def test_no_performance_on_battery(self):
        self.assertEqual(self.s.status()["blocked"], {})
        self.ok("fan_full", True)
        put(f"{SYS}/class/power_supply/ACAD/online", 0)
        self.assertEqual(list(self.s.status()["blocked"]), ["performance"])
        self.assertEqual(self.set("mode", "performance"), {"ok": False, "error": "Performance needs the charger."})
        self.assertEqual((get(f"{LEGION}/powermode"), self.s.hw.fan_full()["on"]), ("255", True))        # nothing else changed either
        self.ok("mode", "quiet")
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")                                  # only known of the Legion
        self.assertEqual(self.s.hw.blocked_modes(), {})

    def test_mode_without_the_legion_driver(self):
        shutil.rmtree(LEGION)
        self.assertEqual(self.s.hw.modes(), ["quiet", "balanced", "performance"])     # the kernel refuses custom there
        self.ok("mode", "quiet")
        self.assertEqual(get(f"{SYS}/firmware/acpi/platform_profile"), "low-power")
        self.assertFalse(self.s.status()["switches"]["overdrive"]["available"])
        self.assertIn("doesn't offer", self.set("overdrive", True)["error"])

    def test_a_change_the_firmware_ignores_is_reported(self):
        hw.wr = lambda p, v: None
        self.assertIn("didn't change", self.set("overdrive", False)["error"])

    def test_driver_error_in_one_file_doesnt_hide_the_rest(self):
        inner = hw.rd
        def broken(p):
            if p.endswith("overdrive"):
                raise OSError(5, "Input/output error")
            return inner(p)
        hw.rd = broken
        st = self.s.status()
        self.assertEqual(st["switches"]["overdrive"], {"available": True, "on": None, "error": "Input/output error"})
        self.assertTrue(st["switches"]["charge_limit"]["on"])

    def test_bad_requests(self):
        for line in (b"nonsense\n", b"[]\n", b'{"cmd":"set"}\n', b'{"cmd":"rm"}\n'):
            self.assertFalse(self.s.answer(line)["ok"])
        self.assertFalse(self.set("overdrive", "1")["ok"])
        self.assertFalse(self.set("cpu_longterm_powerlimit", True)["ok"])

    def test_graphics_waits_for_a_restart(self):
        self.ok("graphics", "discrete")
        self.assertEqual(self.s.graphics(), {"available": True, "mode": "hybrid", "pending": "discrete"})
        self.s = daemon.Service()                                    # a service restart isn't a laptop restart
        self.assertEqual(self.s.graphics()["pending"], "discrete")
        self.ok("graphics", "hybrid")
        self.assertIsNone(self.s.graphics()["pending"])


class OtherLenovo(Base):
    """A V14 G5 IRL (83HD): ideapad_acpi and the kernel's power modes, no Legion driver, no NVIDIA card."""
    def test_only_what_it_has(self):
        shutil.rmtree(LEGION); shutil.rmtree(GPU)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        put(f"{SYS}/class/hwmon/hwmon5/name", "coretemp")
        s = daemon.Service()
        st = s.status()
        self.assertEqual({k for k, v in st["switches"].items() if v["available"]} - {"auto_close"}, {"charge_limit", "fn_lock", "usb_charging"})
        self.assertEqual((st["laptop"]["legion"], st["rtx"], st["graphics"]["available"], st["sensors"]["cpu_temp"]),
                         (False, None, False, 51))
        for q in (dict(key="charge_limit", value=False), dict(key="mode", value="performance")):
            self.assertEqual(s.answer(json.dumps(dict(q, cmd="set"))), {"ok": True})
        self.assertEqual(get(f"{IDEAPAD}/conservation_mode"), "0")


FAKE_SYSTEMCTL = """#!/bin/bash
echo "$@" >> TMP/systemctl.log
user=; [ "$1" = --user ] && { user=1; shift; }
verb=$1; unit=${@: -1}; cg=TMP/sys/fs/cgroup/system.slice/$unit; t=graphical-session; [ "$unit" = legion-session.service ] && t=default
[ -n "$user" ] || [ "$1" != is-active ] || { cat TMP/active-$2 2>/dev/null || echo inactive; exit; }
wants=TMP/home/.config/systemd/user/$t.target.wants
case "$verb$user" in
  enable|restart) mkdir -p $cg ;; disable) rm -rf $cg ;;
  enable1) mkdir -p $wants; ln -sf x $wants/$unit ;; disable1) rm -f $wants/$unit ;;
  is-enabled) if [ "$unit" = legion-system.service ]; then [ -e TMP/old-system-on ]; else [ -e TMP/old-filter-on ]; fi ;;
  start) j=${unit#*@}; python3 -B TMP/runjob "${j%.service}" ;;
esac
""".replace("TMP", TMP)


class LenovoKeys(Base):
    """legion-fn for real, with a fake gdbus that notes each pop-up."""
    def test_fn_lock_shows_without_the_keys_signal(self):
        log = f"{TMP}/osd.log"
        put(log, "")
        put(f"{TMP}/bin/gdbus", f'#!/bin/sh\nfor a; do t="$a"; done; echo "$t" >> {log}'); os.chmod(f"{TMP}/bin/gdbus", 0o755)
        p = subprocess.Popen([sys.executable, f"{APP}/legion/legion-fn"], stdout=subprocess.PIPE, text=True,
                             env=dict(os.environ, LEGION_FN_SYS=SYS, PATH=f"{TMP}/bin:{os.environ['PATH']}"))
        try:
            self.assertIn("started", p.stdout.readline())
            shown = lambda: [l for l in open(log).read().splitlines() if l]
            for n, (value, text) in enumerate(((1, "Fn Lock on"), (0, "Fn Lock off"), (1, "Fn Lock on")), 1):
                real_wr(f"{IDEAPAD}/fn_lock", value)
                for _ in range(60):
                    if len(shown()) >= n:
                        break
                    time.sleep(0.05)
                self.assertEqual(shown()[-1:], [text])
            time.sleep(0.6)
            self.assertEqual(len(shown()), 3, "one pop-up for each change")
        finally:
            p.terminate(); p.wait(); p.stdout.close()


class LegionBase(Base):
    """Camera, RTX HDMI audio, keyboard filter, Lenovo keys: through the real daemon, job and CLI; systemctl is fake."""
    def setUp(self):
        super().setUp()
        put(f"{TMP}/systemctl", FAKE_SYSTEMCTL); os.chmod(f"{TMP}/systemctl", 0o755)
        root, lib = f"{TMP}/root", f"{TMP}/lib"
        shutil.rmtree(lib, ignore_errors=True)
        os.makedirs(f"{lib}/legion"); shutil.copy(f"{APP}/hw.py", lib); shutil.copy(f"{APP}/moves.py", lib)
        shutil.copy(f"{APP}/automation.py", lib)
        shutil.rmtree(f"{TMP}/home", ignore_errors=True)
        flags = {"webcam": (f"{root}/var/lib/webcam-switch/off", "off"), "rtx-hdmi-audio": (f"{root}/etc/rtx-hdmi-audio", "on")}
        for name, (flag, when) in flags.items():
            put(f"{lib}/legion/{name}", f'#!/bin/sh\nmkdir -p {os.path.dirname(flag)}; if [ $1 = {when} ]; then touch {flag}; else rm -f {flag}; fi')
            os.chmod(f"{lib}/legion/{name}", 0o755)
        put(f"{TMP}/runjob", f'import os, runpy\nos.environ["COMPUTER_MANAGER_LIB"] = "{lib}"\nrunpy.run_path("{APP}/computer-manager-job", run_name="__main__")')
        for f in ("systemctl.log", "old-filter-on", "old-system-on"):
            if os.path.exists(f"{TMP}/{f}"):
                os.unlink(f"{TMP}/{f}")
        self.s = daemon.Service()
        self.old_ask = cli.ask
        cli.ask = lambda q, timeout=0: json.loads(json.dumps(self.s.answer(json.dumps(q))))

    def tearDown(self):
        cli.ask = self.old_ask
        super().tearDown()

    def on(self, key):
        return cli.status()["switches"][key]["on"]

    def run_cli(self, *a):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(list(a))
        return rc, out.getvalue() + err.getvalue()


class LegionExtras(LegionBase):
    def test_a_missing_command_doesnt_stop_a_job_halfway(self):
        self.assertEqual(jobs.run("/nonexistent/udevadm", "trigger").returncode, 127)

    def test_switches(self):
        self.assertTrue(self.on("rtx_audio"))            # never switched here: the kernel's normal state
        for key in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys", "legion_power", "legion_session", "keyboard_light"):
            for want in ("off", "on", "off"):
                rc, out = self.run_cli("set", key, want)
                self.assertEqual((key, rc, self.on(key)), (key, 0, want == "on"), out)

    def test_filter_time_keeps_other_options(self):
        put(hw.DEBOUNCE, '["--key", "B=125", "--ms", "45"]')
        self.run_cli("set", "keyboard_filter", "on")
        self.assertEqual(self.run_cli("filter-ms", "60")[0], 0)
        self.assertEqual(json.loads(get(hw.DEBOUNCE)), ["--ms", "60", "--key", "B=125"])
        self.assertEqual(cli.status()["switches"]["keyboard_filter"]["ms"], 60)
        self.assertIn("restart computer-manager-debounce.service", get(f"{TMP}/systemctl.log"))
        for bad in (5, 500, True, "60"):
            self.assertFalse(self.s.answer(json.dumps({"cmd": "set", "key": "filter_ms", "value": bad}))["ok"])

    def old_install(self, auto=True):
        root = f"{TMP}/root"
        for f in jobs.OLD_FILES + [jobs.RTX_TOOL] + ([jobs.RTX_AUTO] if auto else []):
            if not f.endswith(".d"):
                put(root + f, "old")
        put(root + jobs.OLD_UNIT, "[Service]\nExecStart=/usr/bin/python3 /usr/local/bin/key-debounce")
        put(f"{root}{jobs.OLD_UNIT}.d/keys.conf", "[Service]\nExecStart=\nExecStart=/usr/bin/python3 /usr/local/bin/key-debounce --key B=125 --skip \"My Pad\"")
        put(f"{root}/var/lib/webcam-switch/off", "")
        units = f"{TMP}/home/.config/systemd/user"
        put(f"{units}/legion-fn.service", "old"); os.makedirs(f"{units}/graphical-session.target.wants")
        os.symlink("x", f"{units}/graphical-session.target.wants/legion-fn.service")

    def test_transfer_keeps_settings(self):
        self.old_install(); put(f"{TMP}/old-filter-on", "")
        rc, out = self.run_cli("transfer")
        self.assertEqual(rc, 0, out)
        root = f"{TMP}/root"
        self.assertEqual([f for f in jobs.OLD_FILES if os.path.lexists(root + f)], [])
        self.assertTrue(os.path.exists(root + jobs.RTX_TOOL))         # the automatic script needs it
        self.assertEqual(json.loads(get(hw.DEBOUNCE)), ["--key", "B=125", "--skip", "My Pad"])
        self.assertEqual({k: self.on(k) for k in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys")},
                         dict(camera=False, rtx_audio=False, keyboard_filter=True, lenovo_keys=True))
        self.assertFalse(os.path.lexists(f"{TMP}/home/.config/systemd/user/graphical-session.target.wants/legion-fn.service"))
        self.assertEqual(len([f for f in os.listdir(f"{TMP}/state") if f.startswith("legion-backup")]), 1)
        self.run_cli("set", "keyboard_filter", "off"); self.run_cli("set", "lenovo_keys", "off")
        self.assertEqual(self.run_cli("transfer")[0], 0)              # again: what you switched off stays off
        self.assertEqual((self.on("keyboard_filter"), self.on("lenovo_keys")), (False, False))

    def test_transfer_leaves_a_filter_that_was_off(self):
        self.old_install(auto=False)
        self.assertEqual(self.run_cli("transfer")[0], 0)
        self.assertFalse(self.on("keyboard_filter"))
        self.assertFalse(os.path.exists(f"{TMP}/root{jobs.RTX_TOOL}"))

    def test_fresh_laptop(self):
        self.assertEqual(self.run_cli("transfer")[0], 0)
        self.assertEqual({k: self.on(k) for k in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys")},
                         dict(camera=True, rtx_audio=True, keyboard_filter=True, lenovo_keys=True))

    def test_job_error_reaches_the_user(self):
        put(f"{TMP}/lib/legion/webcam", "#!/bin/sh\necho no camera today; exit 1")
        rc, out = self.run_cli("set", "camera", "off")
        self.assertEqual(rc, 1); self.assertIn("no camera today", out)

    def test_never_on_the_v14(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        self.old_install()
        st = cli.status()["switches"]
        for key in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys", "legion_power", "legion_session", "keyboard_light"):
            self.assertFalse(st[key]["available"])
            self.assertEqual(self.run_cli("set", key, "off")[0], 1)
        self.assertFalse(self.s.answer('{"cmd": "transfer"}')["ok"])
        self.assertIn("Nothing to do", self.run_cli("transfer")[1])
        self.assertTrue(os.path.exists(f"{TMP}/root{jobs.OLD_UNIT}"))
        self.assertFalse(os.path.exists(f"{TMP}/systemctl.log"))


class SteamShortcuts(unittest.TestCase):
    """gpu-app --steam: the shortcuts Steam makes for single games start plain steam, without the RTX and MangoHud."""
    LINK = "[Desktop Entry]\nName=%s\nExec=%s\nIcon=steam_icon_1\nType=Application\nCategories=Game;"

    def setUp(self):
        self.home = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.home)
        self.menu, self.desk = f"{self.home}/.local/share/applications", f"{self.home}/Schreibtisch"
        self.gpu = f"{self.home}/.local/bin/steam-gpu"
        for d in (self.menu, self.desk, f"{self.home}/bin"):
            os.makedirs(d)
        put(self.gpu, "#!/bin/sh"); os.chmod(self.gpu, 0o755)
        for tool, does in (("xdg-user-dir", f'echo "{self.desk}"'), ("computerctl", f'[ "$1" = notify ] && echo "$*" >> {self.home}/told'),
                           ("kbuildsycoca6", f"echo x >> {self.home}/refreshed"), ("update-desktop-database", ":")):
            put(f"{self.home}/bin/{tool}", "#!/bin/sh\n" + does); os.chmod(f"{self.home}/bin/{tool}", 0o755)

    def run_it(self, *args):
        return subprocess.run([f"{APP}/legion/gpu-app", *args], capture_output=True, text=True, timeout=30,
                              env=dict(os.environ, HOME=self.home, PATH=f"{self.home}/bin:{os.environ['PATH']}"))

    def exec_line(self, path):
        return [l for l in get(path).splitlines() if l.startswith("Exec=")][0]

    def test_shortcuts_go_through_steam_gpu(self):
        a, b = f"{self.desk}/Some Game's & More.desktop", f"{self.menu}/Some Game's & More.desktop"
        put(a, self.LINK % ("Some Game's & More", "steam steam://rungameid/41")); os.chmod(a, 0o755)
        put(b, self.LINK % ("Some Game's & More", "/usr/bin/steam steam://rungameid/41"))
        before, inode = get(a), os.stat(a).st_ino
        self.assertEqual(self.run_it("--steam").returncode, 0)
        for p in (a, b):
            self.assertEqual(self.exec_line(p), f"Exec={self.gpu} steam://rungameid/41")
        self.assertEqual(get(a), before.replace("Exec=steam ", f"Exec={self.gpu} "))      # nothing else changed
        self.assertEqual((os.stat(a).st_ino, os.stat(a).st_mode & 0o777), (inode, 0o755))   # same icon, still allowed to run
        self.assertEqual(get(f"{self.home}/told").count("Some Game's & More"), 1)            # one notice for both

    def test_a_second_look_writes_nothing(self):
        p = f"{self.menu}/G.desktop"; put(p, self.LINK % ("G", "steam steam://rungameid/41"))
        self.run_it("--steam"); os.utime(p, (1, 1)); os.utime(self.menu, (1, 1))
        for f in ("told", "refreshed"):
            os.unlink(f"{self.home}/{f}")
        self.run_it("--steam")
        self.assertEqual((os.stat(p).st_mtime, os.stat(self.menu).st_mtime), (1, 1))         # or the watcher would never stop
        self.assertFalse(os.path.exists(f"{self.home}/told") or os.path.exists(f"{self.home}/refreshed"))

    def test_other_entries_are_left_alone(self):
        others = {"Steam": "/usr/bin/steam %U", "Store": "steam steam://store", "Mine": "env A=1 steam steam://rungameid/41",
                  "Fixed": f"{self.gpu} steam://rungameid/41", "Zoom": "zoom"}
        for n, e in others.items():
            put(f"{self.desk}/{n}.desktop", self.LINK % (n, e))
        put(f"{self.desk}/notes.txt", "Exec=steam steam://rungameid/41")
        self.run_it("--steam")
        for n, e in others.items():
            self.assertEqual(self.exec_line(f"{self.desk}/{n}.desktop"), "Exec=" + e)
        self.assertEqual(get(f"{self.desk}/notes.txt"), "Exec=steam steam://rungameid/41")
        self.assertFalse(os.path.exists(f"{self.home}/told"))

    def test_auto_does_it_too_and_remove_undoes_it(self):
        a, b = f"{self.desk}/G.desktop", f"{self.menu}/G.desktop"
        for p in (a, b):
            put(p, self.LINK % ("G", "steam steam://rungameid/41"))
        self.run_it("--auto")
        self.assertEqual({self.exec_line(p) for p in (a, b)}, {f"Exec={self.gpu} steam://rungameid/41"})
        self.run_it("--remove", "G")                                                         # put back, not deleted
        self.assertEqual({self.exec_line(p) for p in (a, b)}, {"Exec=steam steam://rungameid/41"})
        self.run_it("--steam"); self.run_it("--auto")
        self.assertEqual({self.exec_line(p) for p in (a, b)}, {"Exec=steam steam://rungameid/41"})

    def test_nothing_without_steam_gpu(self):
        os.unlink(self.gpu)
        p = f"{self.desk}/G.desktop"; put(p, self.LINK % ("G", "steam steam://rungameid/41"))
        self.run_it("--steam")
        self.assertEqual(self.exec_line(p), "Exec=steam steam://rungameid/41")


class SteamGpu(unittest.TestCase):
    """steam-gpu on the charger, started from an app that intel-run keeps on the Intel GPU (Legion, 2026-12-26)."""
    def environment(self, gpu):
        home = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, home)
        os.makedirs(f"{home}/.local/bin"); os.makedirs(f"{home}/.config"); os.makedirs(f"{home}/bin")
        put(f"{home}/steam-gpu", get(f"{APP}/legion/steam-gpu").replace("/usr/bin/steam", f"{home}/bin/fake-steam"))
        shutil.copy(os.path.join(os.path.dirname(HERE), "steps/legion-i9/files/intel-run/intel-run"), f"{home}/.local/bin/intel-run")
        for f, does in ((".local/bin/gpu-run", f"echo {gpu}"), ("bin/pgrep", "exit 1"), ("bin/fake-steam", "env")):
            put(f"{home}/{f}", "#!/bin/sh\n" + does)
        for f in ("steam-gpu", ".local/bin/intel-run", ".local/bin/gpu-run", "bin/pgrep", "bin/fake-steam"):
            os.chmod(f"{home}/{f}", 0o755)
        out = subprocess.run([f"{home}/.local/bin/intel-run", f"{home}/steam-gpu"], capture_output=True, text=True, timeout=30,
                             env=dict(os.environ, HOME=home, PATH=f"{home}/bin:{os.environ['PATH']}", __EGL_VENDOR_LIBRARY_FILENAMES="mesa.json"))
        return dict(l.split("=", 1) for l in out.stdout.splitlines() if "=" in l)

    def test_charger_drops_the_intel_settings(self):
        e = self.environment("nvidia")
        self.assertEqual((e["__VK_LAYER_NV_optimus"], e["__NV_PRIME_RENDER_OFFLOAD"], e["MANGOHUD"]), ("NVIDIA_only", "1", "1"))
        for name in ("DXVK_FILTER_DEVICE_NAME", "VKD3D_FILTER_DEVICE_NAME", "VK_LOADER_DRIVERS_SELECT", "__GLX_VENDOR_LIBRARY_NAME"):
            self.assertNotIn(name, e)
        self.assertEqual(e["__EGL_VENDOR_LIBRARY_FILENAMES"], "mesa.json")                  # Steam's own window stays on Intel

    def test_battery_keeps_them(self):
        e = self.environment("intel")
        self.assertEqual((e["DXVK_FILTER_DEVICE_NAME"], e["VK_LOADER_DRIVERS_SELECT"]), ("Intel", "*intel*"))


class MsiGpuSwitch(unittest.TestCase):
    """The MSI's own Game GPU switcher (its guide step) has the same launchers, and had the same leftovers."""
    def test_nvidia_mode_drops_the_intel_settings(self):
        home = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, home)
        os.makedirs(f"{home}/bin"); os.makedirs(f"{home}/.local/bin")
        put(f"{home}/.local/bin/steam-gpu", "#!/bin/sh\nexport MANGOHUD=1")                      # as it was: MangoHud on for games
        prime = 'export __GLX_VENDOR_LIBRARY_NAME=nvidia __NV_PRIME_RENDER_OFFLOAD=1 __VK_LAYER_NV_optimus=NVIDIA_only; exec "$@"'
        for tool, does in (("pgrep", "exit 1"), ("prime-run", prime), ("systemctl", ":"), ("kwriteconfig6", ":"), ("kbuildsycoca6", ":")):
            put(f"{home}/bin/{tool}", "#!/bin/sh\n" + does); os.chmod(f"{home}/bin/{tool}", 0o755)
        env = dict(os.environ, HOME=home, PATH=f"{home}/bin:{os.environ['PATH']}")
        script = os.path.join(os.path.dirname(HERE), "steps/msi-gf75/files/gpu-switch/install-gpu-switch.sh")
        subprocess.run(["bash", script], env=env, capture_output=True, timeout=30, check=True)
        b = f"{home}/.local/bin"
        put(f"{b}/steam-gpu", get(f"{b}/steam-gpu").replace("/usr/bin/steam", "env #")); put(f"{home}/.config/gpu-mode", "nvidia")
        for cmd in ([f"{b}/steam-gpu"], [f"{b}/gpu-run", "env"]):
            out = subprocess.run([f"{b}/intel-run", *cmd], env=env, capture_output=True, text=True, timeout=30).stdout
            self.assertIn("__VK_LAYER_NV_optimus=NVIDIA_only", out)
            self.assertEqual([l for l in out.splitlines() if l.startswith(("DXVK_FILTER", "VKD3D_FILTER", "VK_LOADER_DRIVERS"))], [])
        self.assertIn("export MANGOHUD=1", get(f"{b}/steam-gpu"))


class LegionServices(LegionBase):
    """0.6.0: legion-system, legion-power, legion-session and the GPU tools move here from stability-tester."""
    def old_services(self, **edit):
        """As Checkup installed them: the packaged scripts without this package's own lines."""
        self.root, self.bin = f"{TMP}/root", f"{TMP}/home/.local/bin"
        for f in ("legion-system", "legion-power", "legion-session", "gpu-run", "game-gpu", "steam-gpu", "gpu-app"):
            text = "".join(l for l in open(f"{OLD_SCRIPTS if f in jobs.SYS_SCRIPTS else APP + '/legion'}/{f}") if "_DMI" not in l and "computer-manager/legion-" not in l and "laptop-control/legion-" not in l)
            text = text.replace('DESKTOP_USER=""', "DESKTOP_USER=me")
            for a, b in edit.get(f.replace("-", "_"), []):
                self.assertIn(a, text)
                text = text.replace(a, b)
            put((f"{self.root}/usr/local/bin/" if f in jobs.SYS_SCRIPTS else self.bin + "/") + f, text.rstrip("\n"))
        put(self.root + jobs.SYS_UNIT, "old"); put(f"{self.root}{jobs.SYS_UNIT}.d/10-modprobe.conf", "old")
        put(self.root + "/etc/pacman.d/hooks/90-legion-reload.hook", "old")
        units = f"{TMP}/home/.config/systemd/user"
        put(f"{units}/legion-session.service", "old"); os.makedirs(f"{units}/default.target.wants")
        os.symlink("x", f"{units}/default.target.wants/legion-session.service")
        put(f"{TMP}/old-system-on", "")

    def test_services_move_with_their_settings(self):
        self.old_services(legion_system=[("RED_PL1=125  ", "RED_PL1=130  "), ("BOOST_ON=80 ", "BOOST_ON=82 ")],
                          legion_session=[("UPDATE_DAYS=7", "UPDATE_DAYS=14")])
        put(f"{self.root}{jobs.SYS_UNIT}.d/mine.conf", "keep me")
        rc, out = self.run_cli("transfer")
        self.assertEqual(rc, 0, out)
        self.assertEqual([f for f in jobs.SYS_FILES if os.path.lexists(self.root + f)], [])
        conf = get(automation.CONF).splitlines()[1:]
        self.assertEqual(sorted(l.split()[0] for l in conf), ["BOOST_ON=82", "DESKTOP_USER=me", "RED_PL1=130"])
        self.assertIn("UPDATE_DAYS=14", get(f"{TMP}/home/.config/computer-manager/legion-session.conf"))
        self.assertEqual(get(self.root + jobs.MODULES), "legion_laptop")
        self.assertTrue(os.path.exists(f"{self.root}{jobs.SYS_UNIT}.d/mine.conf"))
        for t in cli.GPU_TOOLS:                                       # the old paths still work
            self.assertEqual(os.readlink(f"{self.bin}/{t}"), f"{APP}/legion/{t}")
        self.assertFalse(os.path.exists(f"{self.bin}/legion-session"))
        self.assertEqual((self.on("legion_power"), self.on("legion_session")), (True, True))
        backups = [f for d in (f"{TMP}/state", f"{TMP}/home/.local/state/computer-manager") for f in os.listdir(d) if "backup" in f]
        self.assertEqual(len(backups), 2)
        self.run_cli("set", "legion_power", "off"); self.run_cli("set", "legion_session", "off")
        self.assertEqual(self.run_cli("transfer")[0], 0)              # again: what you switched off stays off
        self.assertEqual((self.on("legion_power"), self.on("legion_session")), (False, False))

    def test_changed_code_is_left_alone(self):
        self.old_services(legion_system=[("sleep 2\n", "sleep 3\n")], legion_session=[("sleep 120 ", "sleep 60 ")],
                          gpu_run=[("on_ac=no", "on_ac=yes")])
        rc, out = self.run_cli("transfer")
        self.assertEqual(rc, 1)
        self.assertIn("legion-system on this laptop was changed", out); self.assertIn("legion-session on this laptop has code", out)
        self.assertFalse(cli.status()["switches"]["legion_power"]["available"])     # the old one still does it, so not both
        for p in (self.root + jobs.SYS_UNIT, f"{self.root}/usr/local/bin/legion-system", f"{self.root}/usr/local/bin/legion-power",
                  f"{self.bin}/legion-session", f"{TMP}/home/.config/systemd/user/legion-session.service"):
            self.assertTrue(os.path.exists(p), p)
        self.assertNotIn("legion-system", get(f"{TMP}/systemctl.log").replace("is-enabled", ""))
        self.assertFalse(os.path.islink(f"{self.bin}/gpu-run")); self.assertTrue(os.path.islink(f"{self.bin}/game-gpu"))

    def test_services_that_were_off_stay_off(self):
        self.old_services(); os.unlink(f"{TMP}/old-system-on")
        os.unlink(f"{TMP}/home/.config/systemd/user/default.target.wants/legion-session.service")
        self.assertEqual(self.run_cli("transfer")[0], 0)
        self.assertEqual((self.on("legion_power"), self.on("legion_session")), (False, False))

    def test_scripts_and_units_refuse_the_v14(self):
        put(f"{TMP}/v14", "Lenovo V14 G5 IRL")
        for f in ("legion-session",):
            r = subprocess.run([f"{APP}/legion/{f}", "status"], capture_output=True, text=True, timeout=10,
                               env=dict(os.environ, COMPUTER_MANAGER_DMI=f"{TMP}/v14", HOME=f"{TMP}/nohome"))
            self.assertEqual((r.returncode, r.stdout), (1, ""), f)
            self.assertIn("only works on a Legion", r.stderr)
        self.assertFalse(os.path.exists(f"{TMP}/nohome"))

    def test_v14_keeps_everything_where_it_is(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        self.old_services()
        self.assertIn("Nothing to do", self.run_cli("transfer")[1])
        self.assertTrue(os.path.exists(self.root + jobs.SYS_UNIT) and not os.path.islink(f"{self.bin}/gpu-run"))
        self.assertFalse(os.path.exists(self.root + jobs.MODULES))


KEYFX_CONFIG = """# mine
[default]
effect = "wave"
color = "#00aaff"
follow_kde = true
[battery]
effect = "static"
reactive = "glow"
[game]
effect = "static"
color = "#ff3000"
[games.1245620]
effect = "breathing"
[cycle]
looks = ["auto", "rainbow", "sunset"]
[looks.sunset]
effect = "breathing"
color = "#ff5000"
[fn]
space = "next-look"
f9 = "command:konsole -e btop"
f12 = "off"
[launcher]
items = [ { name = "Fans \\"&\\" Power", icon = "x", command = "y" } ]
"""


class FakeKeyboard(light.Keyboard):
    """What the 048d:c988 does with its reports: stored profiles, direct mode, colours."""
    chip = None

    def __init__(self, path):
        self.fd = -1
        self.profile = self.profile_id()

    def feature(self, nr, buf):
        c = FakeKeyboard.chip
        if c.get("gone"):
            raise OSError(19, "No such device")
        assert len(buf) == 960 and buf[0] == 7
        if nr == 0x07:
            buf[:] = c["answer"].ljust(960, b"\0")
            return buf
        cmd, arg = buf[1], bytes(buf[4:])
        if cmd == light.GET_PROFILE_ID:
            c["answer"] = bytes((7, cmd, 5, 3, c["profile"]))
        elif cmd == light.GET_PROFILE:
            c["answer"] = bytes((7, cmd, 0xC0, 3)) + c["stored"][arg[0]]
        elif cmd == light.SAVE_PROFILE:
            c["stored"][arg[0]] = arg[:buf[2] - 4 + 256 * (buf[2] < 200)]
            c["writes"] += 1
        elif cmd == light.SWITCH_PROFILE:
            c["profile"], c["direct"] = arg[0], False
        elif cmd == light.SET_DIRECT:
            assert arg[1] == c["profile"]
            c["direct"] = arg[0] == 1
        elif cmd == light.COLORS:
            if not c["direct"]:                          # it ignores them
                return buf
            c["colors"] = {arg[i] | arg[i + 1] << 8: tuple(arg[i + 2:i + 5]) for i in range(0, 111 * 5, 5)}
            c["shown"] += 1
        else:
            raise AssertionError(hex(cmd))
        return buf


class Lighting(LegionBase):
    def setUp(self):
        super().setUp()
        shutil.rmtree(f"{TMP}/dev", ignore_errors=True)
        # a stored rainbow: mode 1 over two lights
        rainbow = lambda n: bytes((n, 1, 1, 1, 6, 1, 1, 2, 2, 3, 1, 4, 0, 5, 0, 6, 0, 0, 2, 1, 0, 2, 0))
        FakeKeyboard.chip = dict(profile=2, stored={n: rainbow(n) for n in range(1, 7)}, direct=False, colors={}, writes=0, shown=0)
        self.chip = FakeKeyboard.chip
        self.old = light.Keyboard
        light.Keyboard = FakeKeyboard
        for n, page in ((0, b"\x05\x01\x09\x06"), (3, b"\x05\x01\x06\x89\xff\x09\x07\xa1\x01\x85\x07")):
            put(f"{SYS}/class/hidraw/hidraw{n}/device/uevent", "DRIVER=hid-generic\nHID_ID=0003:0000048D:0000C988\nHID_NAME=ITE")
            with open(f"{SYS}/class/hidraw/hidraw{n}/device/report_descriptor", "wb") as f:
                f.write(page)
        self.fifos = {}
        for n, name, ids, keys in ((4, "ITE Keyboard", "048d c988", "7 ffffffffffffffff"), (5, light.HOTKEYS, "0000 0000", "1 0"),
                                   (6, "Other Keyboard", "1234 5678", "ffffffffffffffff"), (7, "ITE Consumer", "048d c988", "40000000 0")):
            d = f"{SYS}/class/input/event{n}/device"
            put(f"{d}/name", name); put(f"{d}/id/vendor", ids[:4]); put(f"{d}/id/product", ids[5:]); put(f"{d}/capabilities/key", keys)
            os.makedirs(f"{TMP}/dev/input", exist_ok=True)
            os.mkfifo(f"{TMP}/dev/input/event{n}")
            self.fifos[n] = os.open(f"{TMP}/dev/input/event{n}", os.O_RDWR | os.O_NONBLOCK)
        self.done, self.old_calls = [], (light.call, light.launch, lighting.osd, light.steam_game)
        light.call = lambda *c: self.done.append(c[-1])
        light.launch = lambda *c: self.done.append(("launch", *c))
        lighting.osd = self.done.append
        self.game = None
        light.steam_game = lambda: self.game
        self.svc = light.Service()

    def tearDown(self):
        light.Keyboard = self.old
        light.call, light.launch, lighting.osd, light.steam_game = self.old_calls
        self.svc.effects.quiet()
        for fd in [*self.fifos.values(), *self.svc.keys.fds]:
            os.close(fd)
        super().tearDown()

    def steps(self, n=1):
        for _ in range(n):
            self.svc.checked = 0
            self.svc.step()
        time.sleep(0.05)                                 # the keys' actions run beside it

    def event(self, n, kind, code, value, t=None):
        t = time.time() if t is None else t
        os.write(self.fifos[n], light.EVENT.pack(int(t), int(t % 1 * 1e6), kind, code, value))

    def color(self, key):
        return self.chip["colors"][light.LIGHTS[light.KEY_LIGHT[key]]]

    def use(self, text):
        lighting.replace(lighting.CONFIG, text)

    def test_table(self):
        self.assertEqual((len(light.LIGHTS), len(set(light.LIGHTS)), len(light.KEY_LIGHT) - 10, {len(r) for r in light.GRID}), (111, 111, 100, {20}))

    def test_static_color_and_nothing_more_to_send(self):
        self.use('[default]\neffect = "static"\ncolor = "#102030"\nreactive = "off"\n')
        self.steps(3)
        self.assertEqual(set(self.chip["colors"].values()), {(16, 32, 48)}); self.assertEqual(len(self.chip["colors"]), 111)
        self.assertEqual((self.chip["shown"], self.chip["writes"]), (1, 1))
        self.assertEqual(self.chip["stored"][2][:4], bytes((2, 1, 1, 1)))
        again = light.Service(); again.settings(); again.connect()
        self.assertEqual(self.chip["writes"], 1, "the keyboard's memory is only written once")
        self.assertTrue(again.kb)

    def test_every_effect_draws(self):
        fx = light.Effects()
        fx.sound = type("S", (), {"spectrum": light.Spectrum(20), "stop": lambda s: None})()
        fx.sound.spectrum.add([int(20000 * math.sin(k / 3)) for k in range(735)])
        self.assertTrue(max(fx.sound.spectrum.levels) > 0.9)
        for effect in ("visualizer", *lighting.EFFECTS):
            for mode in lighting.REACTIVE:
                if effect == "visualizer" and not fx.sound:
                    continue
                look = {**lighting.BASE, "effect": effect, "reactive": mode, "color": "#zz", "speed": "fast"}      # mistakes don't stop it
                fx.press(5, 10, look)
                f = fx.frame(look, 10.1)
                self.assertEqual(len(f), 111)
                self.assertTrue(all(isinstance(c, int) and 0 <= c <= 255 for p in f for c in p))

    def test_typed_key_glows_and_fades(self):
        self.use('[default]\neffect = "static"\ncolor = "#000000"\nreactive = "glow"\nreactive_color = "#ffffff"\nfade = 0.2\n')
        self.steps()
        self.event(4, 1, 30, 1); self.event(6, 1, 31, 1)
        self.steps(2)
        self.assertGreater(self.color(30)[0], 50)
        self.assertEqual(self.color(31), (0, 0, 0), "another keyboard isn't read")
        time.sleep(0.25); self.steps(2)
        self.assertEqual(self.color(30), (0, 0, 0))
        self.assertNotIn(7, [int(p[-1]) for p, _ in self.svc.keys.fds.values()])

    def test_battery_game_and_picked_look(self):
        self.use(KEYFX_CONFIG)
        look = lambda: (self.steps(), self.svc.look["effect"], self.svc.state["instead"])[1:]
        self.assertEqual(look(), ("wave", ""))
        put(f"{SYS}/class/power_supply/ACAD/online", 0)
        self.assertEqual(look(), ("static", "battery"))
        lighting.pick("sunset")
        self.assertEqual(look(), ("breathing", "")); self.assertEqual(self.svc.look["color"], "#ff5000")
        self.game = 7
        self.assertEqual(look(), ("static", "game")); self.assertEqual(self.svc.look["color"], "#ff3000")
        self.game = 1245620
        self.assertEqual(look(), ("breathing", "game"))

    def test_mistake_in_the_file_keeps_the_last_look(self):
        self.use(KEYFX_CONFIG); self.steps()
        self.use("[default\n"); self.steps()
        self.assertEqual(self.svc.look["effect"], "wave")
        self.assertIn("mistake", json.loads(get(lighting.STATE))["error"])
        self.assertIn("mistake", self.run_cli("light")[1])

    def test_fn_keys(self):
        self.use(KEYFX_CONFIG); self.steps()
        self.chip.update(profile=3, direct=False)        # what the firmware does with Fn+Space
        stored = dict(self.chip["stored"])
        self.event(5, 4, 4, 34)
        self.steps(2)
        self.assertEqual((lighting.picked(), self.done), ("rainbow", ["Keyboard: Rainbow"]))
        self.assertEqual((self.chip["profile"], self.chip["direct"], self.chip["stored"]), (2, True, stored))
        self.done.clear()
        self.event(5, 4, 4, 1); self.event(4, 1, light.KEY_CALC, 1)
        self.steps(2)
        self.assertEqual(self.done, [("launch", "sh", "-c", "konsole -e btop")])     # F12 is off
        self.done.clear()
        for t in (100.0, 100.001, 100.002):
            self.event(4, 1, {100.0: 29, 100.001: 56, 100.002: 15}[t], 1, t)
        for k in (29, 56, 15):
            self.event(4, 1, k, 0, 101)
        self.steps(2)
        self.assertEqual(self.done, ["Overview"])
        self.done.clear()
        for t, k in ((200.0, 29), (200.1, 56), (200.2, 15)):                          # typed Ctrl+Alt+Tab
            self.event(4, 1, k, 1, t)
        self.steps(2)
        self.assertEqual(self.done, [])

    def test_brightness_follows_kde_and_fn_up_down(self):
        self.use('[default]\neffect = "static"\ncolor = "#646464"\nreactive = "off"\n')
        led = f"{SYS}/class/leds/platform::kbd_backlight"
        put(f"{led}/max_brightness", 2); put(f"{led}/brightness", 1)
        self.steps(); self.assertEqual(self.color(30), (50, 50, 50))
        self.event(5, 4, 4, 25)                          # Fn+Down: the keyboard itself went to step 1
        self.steps(2); self.assertEqual((self.color(30), self.done), ((100, 100, 100), ["1"]))
        put(f"{led}/brightness", 0)
        self.steps(); self.assertEqual(self.color(30), (0, 0, 0))

    def test_unplugged_and_back_and_sleep(self):
        self.use('[default]\neffect = "wave"\nreactive = "off"\n')
        self.steps(); self.chip["gone"] = True; self.steps()
        self.assertIsNone(self.svc.kb); self.assertIn("can't reach", self.svc.state["error"])
        self.chip.update(gone=False, direct=False); self.svc.retry = 0
        self.steps(2); self.assertTrue(self.chip["direct"]); self.assertEqual(self.svc.state["error"], "")
        self.chip["direct"] = False; self.svc.asleep -= 60       # slept a minute, keyboard back at its own effect
        self.steps(); self.assertTrue(self.chip["direct"])

    def test_no_such_keyboard(self):
        shutil.rmtree(f"{SYS}/class/hidraw")
        self.steps(2); self.assertIsNone(self.svc.kb)
        self.assertEqual(light.find_keyboard(), None)

    def test_right_interface(self):
        self.assertEqual(light.find_keyboard(), f"{TMP}/dev/hidraw3")

    def test_commands(self):
        self.use(KEYFX_CONFIG)
        before = lighting.load()
        lighting.save(before)
        self.assertEqual(lighting.load(), before)
        self.assertIn("# mine", get(lighting.CONFIG + ".orig"))
        self.assertIn("Sunset (breathing)", self.run_cli("light")[1])
        self.assertEqual(self.run_cli("light", "next")[0], 0); self.assertEqual(lighting.picked(), "rainbow")
        self.assertEqual(self.run_cli("light", "edit", "rainbow", "speed=2.5", "color=FF0000", "--json")[1].strip(), '{"ok": true}')
        self.assertEqual({k: lighting.load()["looks"]["rainbow"][k] for k in ("effect", "speed", "color")}, dict(effect="rainbow", speed=2.5, color="#ff0000"))
        self.assertEqual(self.run_cli("light", "edit", "battery", "effect=off")[0], 0)
        self.assertEqual(lighting.load()["battery"]["effect"], "off")
        self.assertEqual(self.run_cli("light", "new", "My look", "sunset")[0], 0)
        self.assertEqual((lighting.picked(), lighting.load()["looks"]["my_look"]["color"]), ("my_look", "#ff5000"))
        self.assertEqual(self.run_cli("light", "delete", "my_look")[0], 0)
        self.assertEqual((lighting.picked(), lighting.cycle(lighting.load())), ("auto", ["auto", "rainbow", "sunset"]))
        for bad in (["nope"], ["edit", "sunset", "speed=99"], ["edit", "sunset", "color=red; rm"], ["edit", "nope", "speed=1"], ["edit", "sunset", "x=1"],
                    ["new", "sunset"], ["new", "game"], ["new", "a;b"], ["delete", "auto"], ["edit", "sunset"]):
            was = get(lighting.CONFIG)
            self.assertEqual(self.run_cli("light", *bad)[0], 1, bad); self.assertEqual(get(lighting.CONFIG), was)

    def test_keys_with_their_own_color(self):
        self.use(KEYFX_CONFIG + '[default.keys]\n"6d" = "#010203"\n')
        self.steps(); self.assertEqual(self.color(30), (1, 2, 3))
        lighting.pick("sunset"); self.assertNotIn("keys", lighting.merged(lighting.load(), "sunset"), "they belong to one look")
        self.assertEqual(self.run_cli("light", "keys", "sunset", "00FF00", "6d", "f5")[0], 0)
        self.steps(); self.assertEqual((self.color(30), self.chip["colors"][0x1F5]), ((0, 255, 0), (0, 255, 0))); self.assertNotEqual(self.color(31), (0, 255, 0))
        self.assertEqual({l["key"]: l["keys"] for l in cli.status()["light"]["looks"]}["sunset"], {"6d": "#00ff00", "f5": "#00ff00"})
        self.run_cli("light", "edit", "sunset", "speed=2"); self.run_cli("light", "new", "copy", "sunset")
        self.assertEqual(lighting.load()["looks"]["copy"]["keys"]["6d"], "#00ff00")
        self.run_cli("light", "keys", "sunset", "none", "6d", "f5"); self.assertNotIn("keys", lighting.load()["looks"]["sunset"])
        self.game = 7; self.steps(); self.assertNotEqual(self.color(30), (0, 255, 0))
        for bad in (["green", "6d"], ["00ff00", "xyz"], ["00ff00"]):
            self.assertEqual(self.run_cli("light", "keys", "sunset", *bad)[0], 1)

    def test_the_picture_has_every_light(self):
        import re
        ids = re.findall(r'\["([0-9a-f]{2})", "', open(f"{APP}/qml/Board.qml").read()) + [f"f{x}" for x in "56789abcde"]
        self.assertEqual(set(ids), set(light.INDEX))

    def test_default_file(self):
        self.assertEqual({k: v for k, v in lighting.load()["default"].items() if k in lighting.BASE}, lighting.BASE)
        self.assertFalse(os.path.exists(lighting.CONFIG), "looking doesn't make a file, or keyfx's looks wouldn't be taken over")

    def old_keyfx(self):
        self.home = f"{TMP}/home"
        for f in cli.KEYFX_FILES:
            put(f"{self.home}/{f}" + ("/x" if f.endswith(("keyfx", cli.KEYFX_WIDGET)) and "bin" not in f else ""), "old")
        put(f"{self.home}/.local/share/keyfx/venv/big", "x")
        put(f"{self.home}/.config/keyfx/config.toml", KEYFX_CONFIG); put(f"{self.home}/.config/keyfx/current", "sunset")
        for r in ("71-keyfx-keyboard", "70-keyfx-no-gpu-i2c"):
            put(f"{TMP}/root/etc/udev/rules.d/{r}.rules", "old")

    def test_keyfx_goes_and_its_looks_stay(self):
        self.old_keyfx()
        rc, out = self.run_cli("transfer")
        self.assertEqual(rc, 0, out)
        self.assertEqual([f for f in cli.KEYFX_FILES if os.path.lexists(f"{self.home}/{f}")], [])
        self.assertEqual(os.listdir(f"{TMP}/root/etc/udev/rules.d"), [])
        self.assertEqual((get(lighting.CONFIG), lighting.picked(), self.on("keyboard_light")), (KEYFX_CONFIG.strip(), "sunset", True))
        calls = get(f"{TMP}/systemctl.log")
        self.assertLess(calls.index("stop keyfx.service openrgb-server.service"), calls.rindex("start computer-manager-session.service"))
        import tarfile
        state = f"{self.home}/.local/state/computer-manager"
        with tarfile.open(f"{state}/" + next(f for f in os.listdir(state) if f.startswith("keyfx-backup"))) as t:
            self.assertIn(".config/keyfx/config.toml", t.getnames()); self.assertNotIn(".local/share/keyfx/venv/big", t.getnames())
        self.run_cli("set", "keyboard_light", "off")
        self.assertEqual(self.run_cli("transfer")[0], 0); self.assertFalse(self.on("keyboard_light"))

    def test_keyfx_with_a_broken_file_stays(self):
        self.old_keyfx(); put(f"{self.home}/.config/keyfx/config.toml", "[x")
        rc, out = self.run_cli("transfer")
        self.assertEqual(rc, 1); self.assertIn("mistake", out); self.assertTrue(os.path.exists(f"{self.home}/.local/bin/keyfx"))

    def test_lighting_that_was_off_stays_off(self):
        self.old_keyfx(); put(f"{self.home}/.config/computer-manager/legion-session.conf", "KEYBOARD=no  # quiet")
        self.assertEqual(self.run_cli("transfer")[0], 0); self.assertFalse(self.on("keyboard_light"))

    def test_nothing_on_the_v14(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL"); put(f"{TMP}/v14", "Lenovo V14 G5 IRL")
        self.old_keyfx()
        self.assertEqual(self.run_cli("light", "next")[0], 1)
        self.run_cli("transfer")
        self.assertNotIn("light", cli.status())
        self.assertFalse(os.path.exists(lighting.CONFIG)); self.assertTrue(os.path.exists(f"{self.home}/.local/bin/keyfx"))
        r = subprocess.run([sys.executable, f"{APP}/legion/keyboard-light", "check"], capture_output=True, text=True, env=dict(os.environ, COMPUTER_MANAGER_DMI=f"{TMP}/v14"))
        self.assertEqual(r.returncode, 1); self.assertIn("only works on a Legion", r.stderr)

    def test_nothing_to_install(self):
        """Only Python's standard library."""
        import ast
        for f in ("lighting.py", "games.py", "info.py", "desk.py", "macros.py", "automation.py", "power.py", "session.py", "tuning.py", "moved.py", *(f"checkup/{f}" for f in os.listdir(f"{APP}/checkup") if f.endswith(".py")), "checkup-root", "computer-manager-session", "auto-close", "legion/macro-keys", "legion/keyboard-light", "computerctl", "hw.py", "computerctld"):
            for n in ast.walk(ast.parse(open(f"{APP}/{f}").read())):
                for m in [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []:
                    self.assertTrue(m.split(".")[0] in sys.stdlib_module_names or os.path.exists(f"{APP}/{m}.py") or m.split(".")[0] == "checkup", (f, m))


class Msi(LegionBase):
    """The GF75 Thin 10SCXR with msi-ec 0.19 (CONF_G1_1): files, words and refusals as in the driver's source."""
    def setUp(self):
        super().setUp()
        for d in (LEGION, IDEAPAD, f"{SYS}/class/hwmon", f"{SYS}/firmware/acpi"):
            shutil.rmtree(d)
        d = f"{SYS}/class/dmi/id"
        put(f"{d}/product_version", "REV:1.0"); put(f"{d}/product_name", "GF75 Thin 10SCXR")
        put(f"{d}/board_name", "MS-17F4"); put(f"{d}/sys_vendor", "Micro-Star International Co., Ltd.")
        self.ec, self.led = f"{SYS}/devices/platform/msi-ec", f"{SYS}/class/leds/msiacpi::kbd_backlight"
        for n, v in {"fw_version": "17F4EMS1.101", "available_shift_modes": "turbo\neco\ncomfort\nsport", "shift_mode": "unspecified",
                     "available_fan_modes": "auto\nbasic\nadvanced", "fan_mode": "auto", "cooler_boost": "off", "webcam": "on", "webcam_block": "off",
                     "fn_key": "right", "win_key": "left", "cpu/realtime_temperature": 58, "cpu/realtime_fan_speed": 3100,
                     "gpu/realtime_temperature": 41, "gpu/realtime_fan_speed": 0}.items():
            put(f"{self.ec}/{n}", v)
        self.limit = f"{SYS}/class/power_supply/BAT0/charge_control_end_threshold"
        put(self.limit, 0); put(f"{self.led}/brightness", 1); put(f"{self.led}/max_brightness", 3)
        def driver(path, value):
            name, ok = os.path.basename(path), True
            if name == "shift_mode": ok = value in ("eco", "comfort", "sport", "turbo")
            elif name in ("cooler_boost", "webcam", "webcam_block"): ok = value in ("on", "off")
            elif name == "fn_key": ok = value in ("left", "right"); put(f"{self.ec}/win_key", "right" if value == "left" else "left")
            elif name == "charge_control_end_threshold": ok = 10 <= int(value) <= 100
            else: self.assertEqual(path, f"{self.led}/brightness")
            if not ok:
                raise OSError(22, "Invalid argument")
            real_wr(path, value)
        hw.wr = daemon.wr = driver

    def test_status(self):
        st = cli.status()
        self.assertEqual(st["laptop"], dict(name="MSI GF75 Thin 10SCXR", type="MS-17F4", bios="", legion=False, kind="laptop", tuned=False))
        self.assertEqual((st["msi"], st["driver"], st["mode"], st["modes"]), (True, dict(legion=False, ideapad=False, msi=True), None,
                                                                              ["quiet", "balanced", "performance", "turbo"]))
        self.assertEqual({k for k, v in st["switches"].items() if v["available"]} - {"auto_close"}, {"charge_limit", "camera", "fan_full", "fn_left"})
        self.assertEqual(st["sensors"], dict(cpu_temp=58, gpu_temp=None, fans=[dict(name="CPU fan", rpm=3100), dict(name="GPU fan", rpm=0)]))
        self.assertFalse([p for p in self.reads if "gpu/realtime_temp" in p], "asleep, so there's nothing to ask")
        self.assertEqual(st["kbd_backlight"], dict(available=True, level=1, max=3)); self.assertNotIn("light", st)
        rc, out = self.run_cli()
        self.assertEqual(rc, 0); self.assertIn("MSI GF75 Thin 10SCXR (laptop, MS-17F4", out); self.assertIn("NVIDIA", out)
        for word in ("RTX", "Legion", "Lenovo", "not offered"):
            self.assertNotIn(word, out)

    def test_modes(self):
        for mode, word in (("quiet", "eco"), ("balanced", "comfort"), ("performance", "sport"), ("turbo", "turbo")):
            self.assertEqual(self.run_cli("mode", mode)[0], 0)
            self.assertEqual((get(f"{self.ec}/shift_mode"), cli.status()["mode"]), (word, mode))
        self.assertEqual(self.run_cli("mode", "custom")[0], 1)

    def test_switches(self):
        for key, name, on, off in (("fan_full", "cooler_boost", "on", "off"), ("fn_left", "fn_key", "left", "right"), ("camera", "webcam_block", "off", "on")):
            for want in ("on", "off", "on"):
                rc, out = self.run_cli("set", key, want)
                self.assertEqual((rc, get(f"{self.ec}/{name}"), self.on(key)), (0, on if want == "on" else off, want == "on"), out)
        self.assertFalse(os.path.exists(daemon.HOLD), "nothing holds the fans here")
        self.run_cli("set", "fan_full", "on"); self.run_cli("mode", "quiet")
        self.assertTrue(self.on("fan_full"), "a mode doesn't end Cooler Boost")

    def test_camera_from_the_keyboard_and_the_old_switch(self):
        put(f"{self.ec}/webcam", "off")                  # Fn+F6
        self.assertFalse(self.on("camera"))
        self.assertEqual(self.run_cli("set", "camera", "on")[0], 0); self.assertTrue(self.on("camera"))
        put(f"{TMP}/root/var/lib/webcam-switch/off", "")
        self.assertFalse(self.on("camera")); self.assertIn("sudo webcam on", self.run_cli("set", "camera", "on")[1])

    def test_charge_limit(self):
        self.assertFalse(self.on("charge_limit"))
        self.run_cli("set", "charge_limit", "on"); self.assertEqual(get(self.limit), "80")
        self.assertEqual(self.run_cli("charge-level", "60")[0], 0); self.assertEqual(get(self.limit), "60")
        self.run_cli("set", "charge_limit", "off"); self.assertEqual((get(self.limit), self.on("charge_limit")), ("100", False))
        self.run_cli("set", "charge_limit", "on"); self.assertEqual(get(self.limit), "60", "the last level comes back")
        for bad in ("5", "100", "70"):
            self.assertEqual(self.run_cli("charge-level", bad)[0], 1)
        put(self.limit, 72); self.assertEqual(cli.status()["switches"]["charge_limit"], dict(available=True, on=True, level=72))      # KDE set it

    def test_keyboard_light(self):
        self.assertEqual(self.run_cli("kbd-light", "3")[0], 0); self.assertEqual(get(f"{self.led}/brightness"), "3")
        self.assertEqual(self.run_cli("kbd-light", "4")[0], 1)

    def test_speaker_tuning(self):
        home = f"{TMP}/home"
        self.assertEqual(self.run_cli("set", "speaker_tuning", "off")[0], 1)
        put(cli.TUNING, f'#!/bin/sh\nmkdir -p {home}/.local/state/msi-speakers; if [ $1 = off ]; then touch {home}/.local/state/msi-speakers/off; else rm -f {home}/.local/state/msi-speakers/off; fi')
        os.chmod(cli.TUNING, 0o755); put(f"{home}/.local/share/msi-speakers/speakers.wav", "x")
        for want in ("off", "on"):
            self.assertEqual(self.run_cli("set", "speaker_tuning", want)[0], 0); self.assertEqual(self.on("speaker_tuning"), want == "on")

    def test_without_the_full_driver(self):
        shutil.rmtree(self.ec); shutil.rmtree(self.led); os.unlink(self.limit)
        st = cli.status()
        self.assertEqual((st["modes"], {k for k, v in st["switches"].items() if v["available"]} - {"auto_close"}), ([], set()))
        self.assertIn("MSI driver isn't running", self.run_cli()[1])
        self.assertEqual(self.run_cli("set", "fan_full", "on")[0], 1)

    def test_check_and_legion_things_stay_away(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.check(pause=0), 0)
        self.assertIn("msi-ec/shift_mode", out.getvalue())
        self.assertIn("Nothing to do", self.run_cli("transfer")[1])
        self.assertEqual(self.run_cli("light")[0], 1)

    def test_a_lenovo_never_uses_the_msi_way(self):
        shutil.rmtree(self.ec)
        put(f"{SYS}/class/dmi/id/sys_vendor", "LENOVO"); put(self.limit, 80)
        st = cli.status()
        self.assertFalse(st["msi"] or st["switches"]["charge_limit"]["available"] or st["kbd_backlight"]["available"])


macro = script("legion/macro-keys")
autoclose = script("auto-close")
import desk, info, macros


class Info(LegionBase):
    def setUp(self):
        super().setUp()
        self.proc, info.PROC = info.PROC, f"{TMP}/proc"
        put(f"{TMP}/proc/stat", "cpu  100 0 50 800 50 0 0 0 0 0\ncpu0 1 1 1 1"); put(f"{TMP}/proc/meminfo", "MemTotal:  32000000 kB\nMemAvailable: 20000000 kB")
        put(f"{TMP}/proc/cpuinfo", "processor : 0\nmodel name\t: 13th Gen Intel(R) Core(TM) i9-13900HX")
        for n, v in ((0, 1530000), (1, 900000)):
            put(f"{SYS}/devices/system/cpu/cpu{n}/cpufreq/scaling_cur_freq", v); put(f"{SYS}/devices/system/cpu/cpu{n}/cpufreq/cpuinfo_max_freq", 5400000)

    def tearDown(self):
        info.PROC = self.proc
        super().tearDown()

    def test_cpu_and_memory(self):
        self.assertEqual(info.cpu(), dict(ghz=1.53, max_ghz=5.4, cores=[1530, 900], throttle=None, busy=150, total=1000))
        self.assertEqual(info.memory()["used"], 12000000 * 1024)

    def bat(self, **files):
        for n, v in files.items():
            put(f"{SYS}/class/power_supply/BAT0/{n}", v)
        return info.battery()

    def test_battery(self):
        b = self.bat(energy_now=52470000, energy_full=88920000, energy_full_design=99900000, cycle_count=286, technology="Li-ion", power_now=30000000, status="Discharging", temp=200)
        self.assertEqual(b, dict(percent=59.0, now=52.47, full=88.92, design=99.9, cycles=286, chemistry="Li-ion", temp=20, watts=30.0, minutes=105, state="Discharging"))
        self.assertEqual(self.bat(status="Charging")["minutes"], 73)
        self.assertEqual((self.bat(power_now=0, cycle_count=0)["minutes"], info.battery()["cycles"]), (None, None))

    def test_battery_in_ampere_hours(self):
        for n in ("energy_full", "energy_full_design", "power_now"):
            os.unlink(f"{SYS}/class/power_supply/BAT0/{n}")
        b = self.bat(charge_now=2000000, charge_full=4000000, charge_full_design=4500000, voltage_min_design=11400000, voltage_now=12000000, current_now=1000000, status="Discharging")
        self.assertEqual((b["now"], b["full"], b["watts"], b["minutes"]), (22.8, 45.6, 12.0, 114))

    def test_drives(self):
        real = f"{SYS}/devices/pci/nvme/nvme0n1"
        put(f"{real}/device/model", "SAMSUNG X"); put(f"{real}/size", 2 * 10**9); put(f"{real}/nvme0n1p2/partition", 2); put(f"{SYS}/devices/virtual/dm-0/size", 1)
        os.makedirs(f"{SYS}/class/block"); os.makedirs(f"{SYS}/devices/virtual/dm-0/slaves/nvme0n1p2")
        for n, t in (("nvme0n1", real), ("nvme0n1p2", f"{real}/nvme0n1p2"), ("dm-0", f"{SYS}/devices/virtual/dm-0")):
            os.symlink(t, f"{SYS}/class/block/{n}")
        self.assertEqual([info.disk_of(f"/dev/{x}") for x in ("nvme0n1p2", "dm-0", "nvme0n1")], ["nvme0n1"] * 3)
        put(f"{TMP}/proc/self/mounts", "/dev/nvme0n1p2 / btrfs rw 0 0\n/dev/nvme0n1p2 /home btrfs rw 0 0\ntmpfs /tmp tmpfs rw 0 0\n//nas/x /mnt cifs rw 0 0\n/dev/sdz1 /gone\\040disk ext4 rw 0 0")
        old, os.statvfs = os.statvfs, lambda p: type("S", (), dict(f_blocks=10**9, f_bfree=2 * 10**8, f_frsize=1000))() if p == "/" else (_ for _ in ()).throw(OSError(2, "gone"))
        try:
            self.assertEqual(info.drives(), [dict(where="/", disk="nvme0n1", model="SAMSUNG X", used=8 * 10**11, total=10**12)])
        finally:
            os.statvfs = old
        self.assertIn(dict(name="Drives", value="SAMSUNG X (1.0 TB)"), info.device())

    def test_device_never_asks_the_card(self):
        rows = {r["name"]: r["value"] for r in info.device()}
        self.assertEqual((rows["Model"], rows["Processor"]), ("Legion Pro 7 16IRX8H", "13th Gen Intel Core i9-13900HX"))
        self.assertEqual(self.run_cli("info")[0], 0); self.assertEqual(self.run_cli("--json")[0], 0)
        self.assertFalse([p for p in self.reads if GPU in p and not p.endswith(hw.RTX_SAFE)])


class Tuning(LegionBase):
    """A driver that keeps limits in the firmware's range for the mode, like the 16IRX8H's"""
    RANGE = {"cpu_longterm_powerlimit": (55, 130), "cpu_shortterm_powerlimit": (55, 188), "gpu_ppab_powerlimit": (0, 25)}

    def setUp(self):
        super().setUp()
        self.h = f"{SYS}/class/hwmon/hwmon5"
        for n, v in dict(cpu_longterm_powerlimit=80, cpu_shortterm_powerlimit=150, gpu_ppab_powerlimit=15, fancurve_speed_unit="level",
                         fan1_level_rpm_table="1600 2000 2400 2800 3200 3600 4000 4400 4900 5400").items():
            put(f"{LEGION}/{n}", v)
        for i in range(1, 11):
            put(f"{self.h}/pwm1_auto_point{i}_pwm", 0)
        put(f"{SYS}/class/dmi/id/bios_version", "XXCN01WW")                  # one whose controller takes a curve
        put(f"{TMP}/boot", "one")
        self.writes = []
        old = hw.wr
        def driver(path, value):
            self.writes.append((os.path.basename(path), value))
            if os.path.basename(path) in self.RANGE:
                low, high = self.RANGE[os.path.basename(path)]
                value = max(low, min(high, value))
            old(path, value)
        hw.wr = driver
        self.boot, tuning.BOOT_ID = tuning.BOOT_ID, f"{TMP}/boot"

    def tearDown(self):
        tuning.BOOT_ID = self.boot
        super().tearDown()

    def limit(self, name):
        return int(get(f"{LEGION}/{name}"))

    def test_limits_only_in_custom_mode(self):
        self.assertEqual(self.run_cli("tuning", "cpu_long", "120")[0], 0)
        self.assertEqual(self.limit("cpu_longterm_powerlimit"), 80); self.assertFalse(self.writes)
        self.run_cli("mode", "custom"); self.s.tuner.step()
        self.assertEqual(self.limit("cpu_longterm_powerlimit"), 120)
        # the firmware's own range wins, and that's said
        rc, out = self.run_cli("tuning", "cpu_long", "150")
        self.assertEqual((rc, self.limit("cpu_longterm_powerlimit")), (0, 130)); self.assertIn("the laptop made it 130 W", out)
        n = len(self.writes); self.s.tuner.step(); self.s.tuner.step(now=time.monotonic() + 100); self.assertEqual(len(self.writes), n)      # and isn't fought
        # something else changed it: put back at the next look
        put(f"{LEGION}/cpu_longterm_powerlimit", 80); self.s.tuner.step(now=time.monotonic() + 200)
        self.assertEqual(self.limit("cpu_longterm_powerlimit"), 130)
        # one setting back, then all of it: Lenovo's value from before the first change
        self.run_cli("tuning", "cpu_short", "170"); self.assertEqual(self.limit("cpu_shortterm_powerlimit"), 170)
        self.run_cli("tuning", "cpu_short", "normal"); self.assertEqual(self.limit("cpu_shortterm_powerlimit"), 150)
        self.run_cli("tuning", "off"); self.assertEqual(self.limit("cpu_longterm_powerlimit"), 80); self.assertFalse(os.path.exists(tuning.BEFORE))

    def test_nonsense_is_refused(self):
        for a in (("cpu_long", "400"), ("cpu_long", "5"), ("nothing", "5"), ("curve", "1", "1"), ("curve", *"5432111111"), ("curve", *"1111111111"),
                  ("clocks", "900", "0"), ("clocks", "-50", "0"), ("set", "[]"), ("set", '{"values": {"cpu_long": true}}')):
            self.assertEqual(self.run_cli("tuning", *a)[0], 1, a)
        self.run_cli("tuning", "cpu_short", "100"); self.assertEqual(self.run_cli("tuning", "cpu_long", "120")[0], 1)       # long above short
        self.assertFalse(self.writes)

    def test_fan_curve(self):
        self.run_cli("mode", "custom")
        for i, v in enumerate((1, 2, 3, 4, 5, 6, 7, 8, 8, 8), 1):
            put(f"{self.h}/pwm1_auto_point{i}_pwm", v * 255 // 10)
        own = [1, 2, 3, 4, 5, 6, 7, 8, 8, 8]
        self.assertEqual(self.s.tuner.status()["curve"]["normal"], own)
        want = ["1", "1", "2", "3", "4", "5", "6", "7", "9", "10"]
        self.assertEqual(self.run_cli("tuning", "curve", *want)[0], 0)
        self.assertEqual(self.s.tuner.curve_now(), list(map(int, want)))
        self.assertEqual(self.s.tuner.status()["curve"]["normal"], own)
        self.run_cli("tuning", "curve", "normal"); self.assertEqual(self.s.tuner.curve_now(), own)
        put(f"{LEGION}/fancurve_speed_unit", "percent")          # an older driver would write percentages: never
        n = len(self.writes); rc, out = self.run_cli("tuning", "curve", *want)
        self.assertEqual((rc, len(self.writes)), (1, n)); self.assertIn("this version of the Legion driver", out)

    def test_no_curve_on_the_16irx8h(self):
        put(f"{SYS}/class/dmi/id/bios_version", "KWCN54WW"); self.run_cli("mode", "custom")
        rc, out = self.run_cli("tuning", "curve", *"1123456888"); self.assertEqual(rc, 1); self.assertIn("ignores", out)
        self.s.tuner.set["curve"] = [1, 1, 2, 3, 4, 5, 6, 8, 8, 8]                                     # saved by 0.11.3
        self.assertEqual(self.run_cli("tuning", "cpu_long", "100")[0], 0); self.assertIsNone(self.s.tuner.set["curve"])
        self.assertEqual([w[0] for w in self.writes if "pwm" in w[0]], []); self.assertIn("not offered", self.run_cli("tuning")[1])

    def test_the_rtx_is_left_asleep(self):
        self.run_cli("mode", "custom"); self.run_cli("tuning", "gpu_boost", "25"); self.run_cli("tuning", "clocks", "100", "400")
        for _ in range(9):
            self.s.tuner.step()
        self.assertNotIn("gpu_ppab_powerlimit", [w[0] for w in self.writes]); self.assertNotIn(tuning.GPU_UNIT, get(f"{TMP}/systemctl.log") if os.path.exists(f"{TMP}/systemctl.log") else "")
        self.assertIn("RTX asleep", self.run_cli("tuning")[1])
        put(f"{GPU}/power/runtime_status", "active")
        for _ in range(9):
            self.s.tuner.step()
        self.assertEqual(self.limit("gpu_ppab_powerlimit"), 25)
        self.assertEqual(get(f"{TMP}/systemctl.log").count(tuning.GPU_UNIT), 1)                    # once per time it's awake
        # switched off while asleep: the card is told when it's awake again
        put(f"{GPU}/power/runtime_status", "suspended"); self.s.tuner.step(); self.run_cli("tuning", "clocks", "off")
        self.assertTrue(self.s.tuner.busy()); put(f"{GPU}/power/runtime_status", "active")
        for _ in range(9):
            self.s.tuner.step()
        self.assertEqual(get(f"{TMP}/systemctl.log").count(tuning.GPU_UNIT), 2); self.assertFalse(os.path.exists(tuning.GPU_MARK))

    def test_custom_chosen_again(self):
        """Any write of the mode may put Lenovo's limits back, also when it was Custom already (Doom Eternal, 2026-12-23)"""
        put(f"{LEGION}/gpu_ctgp_powerlimit", 80); put(f"{GPU}/power/runtime_status", "active"); self.run_cli("mode", "custom"); self.run_cli("tuning", "full")
        old, modes = hw.wr, []
        def resets(path, value):
            old(path, value)
            if path.endswith("/powermode"):
                modes.append(value); put(f"{LEGION}/gpu_ctgp_powerlimit", 80); put(f"{LEGION}/gpu_ppab_powerlimit", 15)
        hw.wr = resets
        try:
            self.run_cli("mode", "custom"); self.assertEqual((modes, self.limit("gpu_ctgp_powerlimit")), ([], 150))       # nothing to change, so nothing written
            self.run_cli("mode", "performance"); self.run_cli("mode", "custom")                                           # there and back between two looks
            self.assertEqual(self.limit("gpu_ctgp_powerlimit"), 150)
            put(f"{LEGION}/gpu_ctgp_powerlimit", 80)                                                                      # the firmware was still busy switching
            now = time.monotonic(); self.s.tuner.step(now + 1); self.s.tuner.step(now + tuning.SETTLE + 1)
            self.assertEqual(self.limit("gpu_ctgp_powerlimit"), 150)
            self.run_cli("tuning", "off"); self.assertEqual(self.limit("gpu_ctgp_powerlimit"), 80)                         # and Lenovo's own value is still known
        finally:
            hw.wr = old

    def test_full_power(self):
        put(f"{LEGION}/gpu_ctgp_powerlimit", 80); put(f"{GPU}/power/runtime_status", "active"); self.run_cli("mode", "custom")
        self.assertEqual(self.run_cli("tuning", "full")[0], 0); self.assertEqual((self.limit("gpu_ctgp_powerlimit"), self.limit("gpu_ppab_powerlimit")), (150, 25))
        self.run_cli("tuning", "off"); self.assertEqual((self.limit("gpu_ctgp_powerlimit"), self.limit("gpu_ppab_powerlimit")), (80, 15))

    def test_a_crash_ends_the_overclock(self):
        put(f"{GPU}/power/runtime_status", "active"); self.run_cli("tuning", "clocks", "150", "0")
        self.assertTrue(os.path.exists(tuning.GPU_MARK))
        self.assertTrue(tuning.Tuner(self.s.hw, print).set["clocks_on"])                             # the service restarted, the laptop didn't
        put(f"{TMP}/boot", "two")
        t = tuning.Tuner(self.s.hw, lambda *a: None)
        self.assertEqual((t.set["clocks_on"], t.set["stopped"]), (False, True)); self.assertFalse(os.path.exists(tuning.GPU_MARK))
        t.change(dict(t.set, clocks_on=True)); self.assertFalse(t.set["stopped"])
        t.stop(); put(f"{TMP}/boot", "three")                                                        # a normal shutdown
        self.assertTrue(tuning.Tuner(self.s.hw, print).set["clocks_on"])

    def test_the_card_tool(self):
        tool = script("legion/gpu-tuning")
        calls, offs = [], {0: 0, 2: 0}
        class Lib:
            nvmlInit_v2 = nvmlShutdown = staticmethod(lambda: calls.append("lib") or 0)
            nvmlDeviceGetHandleByIndex_v2 = staticmethod(lambda i, d: 0)
            @staticmethod
            def nvmlDeviceGetClockOffsets(dev, o):
                o = o._obj
                if o.version != 0x1000018: return 3
                o.offset, o.low, o.high = offs[o.type], -1000, 120
                return 0
            @staticmethod
            def nvmlDeviceSetClockOffsets(dev, o):
                offs[o._obj.type] = o._obj.offset
                return 0
        put(f"{TMP}/state/tuning.json", json.dumps(dict(clocks_on=True, clocks=dict(core=150, mem=100))))
        with contextlib.redirect_stdout(io.StringIO()):
            tool.main(Lib()); self.assertFalse(calls)                                                # asleep: the library isn't even opened
            put(f"{GPU}/power/runtime_status", "active"); tool.main(Lib())
            self.assertEqual(offs, {0: 120, 2: 100})                                                   # the driver's own maximum
            self.assertEqual(json.loads(get(tuning.GPU_RESULT))["core"], {"now": 120, "high": 120})
            put(f"{TMP}/state/tuning.json", json.dumps(dict(clocks_on=False, clocks=dict(core=150, mem=100)))); tool.main(Lib())
            self.assertEqual(offs, {0: 0, 2: 0})

    def test_automation_settings(self):
        old = automation.OLD_CONFS
        put(old[0], "# mine\nRED_PL1=110   # quieter\nSETTLE=2"); put(old[1], "AUDIO_PS=no")
        automation.take_over()                                                                         # two files become one
        self.assertEqual(get(automation.CONF), "# mine\nRED_PL1=110   # quieter\nSETTLE=2\nAUDIO_PS=no")
        self.assertFalse(any(map(os.path.exists, old)))
        self.assertIn("110 W", self.run_cli("automation")[1])
        for name, word, line in (("RED_PL1", "140", "RED_PL1=140"), ("QUIET_CAP", "2.5", "QUIET_CAP=2500000"), ("PERF_BOOST", "off", "PERF_BOOST=no")):
            self.assertEqual(self.run_cli("automation", name, word)[0], 0); self.assertIn(line, get(automation.CONF))
        self.assertTrue(get(automation.CONF).startswith("# mine\nSETTLE=2\nAUDIO_PS=no"))
        for a in (("BOOST_ON", "70"), ("RED_PL1", "20"), ("RED_PL1", "500"), ("SETTLE", "1"), ("PERF_BOOST", "$(x)"), ("USB_RPM", "5"), ("X", "1")):
            before = get(automation.CONF); self.assertEqual(self.run_cli("automation", *a)[0], 1, a); self.assertEqual(get(automation.CONF), before)
        self.assertEqual(self.run_cli("automation", "UPDATE_DAYS", "14")[0], 0); self.assertIn("UPDATE_DAYS=14", get(automation.SESSION_CONF))
        names = [r[0] for rows in automation.TABLE.values() for r in rows]                          # each one really exists
        self.assertEqual(names, [x["name"] for x in automation.shown()]); self.assertEqual(len(names), len(set(names)))


class PowerModes(LegionBase):
    """power.py does what the shell scripts did: both run on the same laptop, and the files have to end up the same."""
    MODES = ("low-power", "quiet", "balanced", "performance", "custom")

    def setUp(self):
        super().setUp()
        self.slept, self.said = [], []
        self.s.power.sleep, self.s.power.log = self.slept.append, lambda *a: self.said.append(" ".join(map(str, a)))
        self.cpu = f"{SYS}/devices/system/cpu"
        put(f"{SYS}/class/dmi/id/product_version", "Legion Pro 7 16IRX8H"); put(f"{TMP}/legion", "Legion Pro 7 16IRX8H")
        put(f"{self.cpu}/intel_pstate/no_turbo", 0)
        for i, top in enumerate((5400000, 5400000, 3900000)):
            put(f"{self.cpu}/cpu{i}/cpufreq/cpuinfo_max_freq", top); put(f"{self.cpu}/cpu{i}/cpufreq/scaling_max_freq", top)
        put(f"{SYS}/class/power_supply/ACAD/online", 1); put(f"{SYS}/bus/pci/rescan", "")
        for d, driver in (("0000:00:1f.3", "snd_hda_intel"), ("0000:02:00.0", "nvme"), ("0000:01:00.0", "nvidia"), ("0000:00:14.0", None)):
            put(f"{SYS}/bus/pci/devices/{d}/power/control", "on")
            if driver:
                os.makedirs(f"{SYS}/bus/pci/drivers/{driver}", exist_ok=True); os.symlink(f"{SYS}/bus/pci/drivers/{driver}", f"{SYS}/bus/pci/devices/{d}/driver")
        put(f"{SYS}/bus/usb/devices/1-1/power/control", "on")
        put(f"{SYS}/module/snd_hda_intel/parameters/power_save", 0); put(f"{SYS}/module/snd_hda_intel/parameters/power_save_controller", "N")
        put(f"{TMP}/proc/sys/vm/dirty_writeback_centisecs", 500)

    def tree(self, root):
        return {os.path.relpath(os.path.join(d, f), root): get(os.path.join(d, f)) for top in ("sys", "proc") for d, _, fs in os.walk(f"{root}/{top}") for f in fs}

    def test_same_as_the_shell_scripts(self):
        settings = ("", "QUIET_CAP=1500000\nBALANCED_CAP=9000000\nPERF_FULLSPEED=yes\nNVME_RPM=yes\nUSB_RPM=yes\nWAKE_ALWAYS=yes", "FAN_CONTROL=no\nTUNABLES=no\nDGPU_WAKE=no",
                    "PCI_RPM=no\nAUDIO_PS=no\nWRITEBACK=no")
        n = 0
        for conf in settings:
            for mode in self.MODES:
                for charger in (1, 0):
                    # both start from the other power source's state, so there's something to undo
                    put(f"{SYS}/firmware/acpi/platform_profile", mode); put(f"{SYS}/class/power_supply/ACAD/online", charger)
                    put(f"{LEGION}/fan_unlock", 1); put(f"{LEGION}/fan_fullspeed", 1)
                    shutil.rmtree(f"{TMP}/copy", ignore_errors=True)
                    for d in ("sys", "proc"):
                        shutil.copytree(f"{TMP}/{d}", f"{TMP}/copy/{d}", symlinks=True)
                    put(f"{TMP}/old.conf", conf)
                    for f in ("legion-system", "legion-power"):
                        text = open(f"{OLD_SCRIPTS}/{f}").read().replace(f"/etc/laptop-control/{f}.conf", f"{TMP}/old.conf")
                        text = text.replace("/usr/lib/laptop-control/legion/legion-power", f"{TMP}/bin/legion-power").replace("EVENTS=/run/legion-system", f"EVENTS={TMP}/copy/events")
                        put(f"{TMP}/bin/{f}", text.replace("$SYS/devices/platform/legion", "$SYS/bus/platform/devices/PNP0C09:00").replace("sleep 1", "sleep 0"))
                        os.chmod(f"{TMP}/bin/{f}", 0o755)
                    r = subprocess.run(["sh", f"{TMP}/bin/legion-system"], env=dict(os.environ, SYS_ROOT=f"{TMP}/copy", ONCE="1", LAPTOP_CONTROL_DMI=f"{TMP}/legion"), capture_output=True, text=True, timeout=20)
                    self.assertIn("started", r.stdout, r.stderr)
                    put(automation.CONF, conf); self.s.power.start()
                    was = self.tree(f"{TMP}/copy")
                    if mode == "custom" and "FAN_CONTROL=no" not in conf:                                # on purpose: the script ran the fans hard here
                        self.assertEqual(was[os.path.relpath(f"{LEGION}/fan_unlock", TMP)], "1"); was[os.path.relpath(f"{LEGION}/fan_unlock", TMP)] = "0"
                    self.assertEqual(self.tree(f"{TMP}"), was, (conf, mode, charger)); n += 1
        self.assertEqual(n, 40)

    def test_through_a_day(self):
        p = self.s.power
        rapl = power.LONG_POWER; put(rapl, 80000000); p.start()
        def mode(m):
            put(f"{SYS}/firmware/acpi/platform_profile", m); p.step()
        mode("performance"); self.assertEqual(get(rapl), "125000000")                                 # the new board only gives 80 W
        h = f"{SYS}/class/hwmon/hwmon5/temp1_input"
        def heat(t, looks, unlock):
            put(h, t)
            for _ in range(looks):
                p.step()
            self.assertEqual((t, get(f"{LEGION}/fan_unlock")), (t, unlock))
        heat(79000, 20, "0"); heat(80000, 1, "0"); heat(60000, 1, "0"); heat(80000, 1, "0"); heat(82000, 1, "1")       # a short peak doesn't count
        heat(62000, 14, "1"); heat(83000, 1, "1"); heat(76000, 20, "1"); heat(75000, 14, "1"); heat(75000, 1, "0")    # calm for 30 s in a row
        mode("custom")                               # the same there
        heat(60000, 1, "0"); heat(85000, 2, "1"); heat(76000, 16, "1"); heat(74000, 15, "0"); heat(85000, 2, "1")
        mode("quiet"); self.assertEqual((get(f"{LEGION}/fan_unlock"), p.boost), ("0", False)); put(h, 51000)
        mode("performance"); mode("balanced"); self.assertEqual(get(rapl), "80000000"); self.assertEqual(get(f"{self.cpu}/cpu0/cpufreq/scaling_max_freq"), "3800000")
        mode("performance"); put(f"{SYS}/class/power_supply/ACAD/online", 0); p.step()                  # unplugged
        self.assertEqual((get(rapl), get(f"{SYS}/bus/pci/devices/0000:00:14.0/power/control"), get(f"{SYS}/bus/pci/devices/0000:01:00.0/power/control")), ("80000000", "auto", "on"))
        self.run_cli("automation", "TUNABLES", "off"); self.assertEqual(get(f"{SYS}/bus/pci/devices/0000:00:14.0/power/control"), "on")   # switched off: undone
        put(power.HOLD, "{}"); put(f"{LEGION}/fan_unlock", 1); mode("quiet"); self.assertEqual(get(f"{LEGION}/fan_unlock"), "1")      # full speed is held
        self.assertEqual(get(f"{self.cpu}/intel_pstate/no_turbo"), "1")
        # asleep and back: only then the card is woken
        self.assertEqual(get(f"{LEGION}/notify_dgpu"), ""); p.asleep -= 60; p.step(); self.assertEqual(get(f"{LEGION}/notify_dgpu"), "1")
        # off: nothing more happens
        self.run_cli("set", "legion_power", "off"); self.assertFalse(p.on()); self.assertFalse(self.on("legion_power"))

    def test_boot_waits_for_nobody(self):
        """On the real Legion (2026-12-23) start took 20 s, and that then looked like a sleep and woke the RTX"""
        p, asked, now = self.s.power, [], time.time
        p.kde_profile = lambda m: asked.append(m)
        p.start(); self.assertEqual(asked, [])
        time.time = lambda: now() + 500                  # the clock is corrected
        try:
            p.step(); p.step(); self.s.tuner.step()
        finally:
            time.time = now
        self.assertEqual(asked, ["balanced"]); self.assertEqual(get(f"{LEGION}/notify_dgpu"), ""); self.assertNotIn("back from sleep", self.said)

    def test_refused_turbo_is_tried_again(self):
        p, old = self.s.power, hw.wr
        tries = []
        def refuse(path, v):
            if path.endswith("no_turbo"):
                tries.append(v); raise OSError(1, "no")
            old(path, v)
        p.start(); hw.wr = refuse; put(f"{SYS}/firmware/acpi/platform_profile", "quiet")
        for _ in range(8):
            p.step()
        self.assertGreaterEqual(len(tries), 6); self.assertIn("the firmware refuses the turbo setting; trying again in 30 s", self.said)

    def test_programs_it_starts(self):
        log = f"{TMP}/pp.log"
        put(f"{TMP}/ppctl", f'#!/bin/sh\necho "$@" >> {log}\n[ "$1" = get ] && echo balanced; true'); os.chmod(f"{TMP}/ppctl", 0o755)
        put(f"{TMP}/root/usr/lib/systemd/system/nvidia-powerd.service", "x"); put(f"{TMP}/root/usr/local/bin/rtx-hdmi-auto", "x"); os.chmod(f"{TMP}/root/usr/local/bin/rtx-hdmi-auto", 0o755)
        old, hw.PPCTL = hw.PPCTL, f"{TMP}/ppctl"
        outside = []; self.s.power.outside = lambda *c: outside.append(c)
        try:
            put(f"{SYS}/firmware/acpi/platform_profile", "performance"); self.s.power.start(); self.s.power.step()
            self.assertIn("set performance", get(log)); self.assertIn("--no-block start nvidia-powerd.service", get(f"{TMP}/systemctl.log"))
            put(f"{SYS}/class/power_supply/ACAD/online", 0); put(f"{TMP}/active-nvidia-powerd.service", "active"); self.s.power.step()
            self.assertIn("--no-block stop nvidia-powerd.service", get(f"{TMP}/systemctl.log"))
            put(f"{TMP}/ppctl", f'#!/bin/sh\nexit 1'); os.chmod(f"{TMP}/ppctl", 0o755); put(f"{SYS}/firmware/acpi/platform_profile", "quiet"); self.s.power.step()
            self.assertTrue(self.s.power.kde_waits)                                                     # not there yet: asked again at the next look
            put(f"{TMP}/ppctl", f'#!/bin/sh\necho "$@" >> {log}\n[ "$1" = get ] && echo balanced; true'); os.chmod(f"{TMP}/ppctl", 0o755); self.s.power.step()
            self.assertFalse(self.s.power.kde_waits); self.assertIn("set power-saver", get(log))
            self.assertEqual(outside, [(power.HDMI_TOOL,)])                                             # once, not again and again
        finally:
            hw.PPCTL = old; os.unlink(f"{TMP}/active-nvidia-powerd.service")

    def test_custom_mode_stays(self):
        """power-profiles-daemon also writes platform_profile when its profile is set, which ends Custom mode (seen 2026-12-23)"""
        put(f"{TMP}/profile", "balanced")
        put(f"{TMP}/ppctl", f"""#!/bin/sh
[ "$1" = get ] && exec cat {TMP}/profile
echo "$2" > {TMP}/profile
case "$2" in performance) p=performance; n=3 ;; balanced) p=balanced; n=2 ;; *) p=low-power; n=1 ;; esac
echo $p > {SYS}/firmware/acpi/platform_profile; echo $n > {LEGION}/powermode"""); os.chmod(f"{TMP}/ppctl", 0o755)
        old, hw.PPCTL, wr = hw.PPCTL, f"{TMP}/ppctl", hw.wr
        def both(path, value):                           # the two files are one setting in the driver
            wr(path, value)
            if path.endswith("/powermode"):
                put(f"{SYS}/firmware/acpi/platform_profile", {"1": "low-power", "2": "balanced", "3": "performance", "255": "custom"}[str(value)])
        hw.wr = both
        try:
            self.s.power.start(); self.s.power.step()
            self.assertEqual(self.run_cli("mode", "custom")[0], 0)
            for _ in range(20):
                self.s.power.step()
            self.assertEqual((get(f"{LEGION}/powermode"), get(f"{TMP}/profile")), ("255", "performance"))      # Custom, and the CPU's preference with it
            self.run_cli("mode", "balanced"); self.s.power.step(); self.assertEqual(get(f"{TMP}/profile"), "balanced")
            self.run_cli("set", "fan_full", "on")        # goes to Custom too
            for _ in range(20):
                self.s.power.step(); self.s.hold_step()
            self.assertTrue(self.s.hold); self.assertEqual(get(f"{LEGION}/powermode"), "255")
            self.run_cli("set", "fan_full", "off")
        finally:
            hw.PPCTL, hw.wr = old, wr

    def test_never_elsewhere(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        self.assertFalse(self.s.power.on()); self.assertEqual(self.run_cli("automation", "RED_PL1", "130")[0], 1)


class SessionService(LegionBase):
    def setUp(self):
        super().setUp()
        self.old = dict(session.PARTS)
        self.log = f"{TMP}/parts.log"; put(self.log, "")
        self.conf = f"{TMP}/part.conf"; put(self.conf, "1")
        for key, line, legion, always, conf in (("lenovo_keys", "exec sleep 60", True, False, None), ("keyboard_light", "exit 0", True, False, None),
                                                ("legion_session", "sleep 60 & wait", True, True, self.conf), ("auto_close", "exit 3", False, False, None)):
            session.PARTS[key] = (["sh", "-c", f"echo {key} >> {self.log}; {line}"], legion, always, conf)

    def tearDown(self):
        session.PARTS.update(self.old); super().tearDown()

    def begun(self, key):
        time.sleep(0.15)
        return get(self.log).split().count(key)

    def test_takes_over_the_separate_services(self):
        for k in ("lenovo_keys", "auto_close"):
            os.makedirs(os.path.dirname(session.old_link(k)), exist_ok=True); os.symlink("/gone", session.old_link(k))
        self.assertEqual({k: self.on(k) for k in session.PARTS}, dict(lenovo_keys=True, keyboard_light=False, legion_session=False, auto_close=True))   # also before it ran
        with contextlib.redirect_stdout(io.StringIO()):
            agent.take_over(); agent.take_over()
        self.assertFalse(any(os.path.lexists(session.old_link(k)) for k in session.PARTS))
        self.assertEqual(json.loads(get(session.FILE)), dict(lenovo_keys=True, keyboard_light=False, legion_session=False, auto_close=True))
        self.assertIn("--user stop laptop-control-fn.service laptop-control-autoclose.service", get(f"{TMP}/systemctl.log"))

    def test_runs_and_stops_parts(self):
        with contextlib.redirect_stdout(io.StringIO()):
            a = agent.Agent(True)
            a.step(); self.assertFalse(a.running)
            for k in session.PARTS:
                session.set_part(k, True)
            a.step(); self.assertEqual([self.begun(k) for k in session.PARTS], [1, 1, 1, 1])
            a.step(); a.wait = {k: v if v == float("inf") else 0 for k, v in a.wait.items()}; a.step()
            self.assertEqual([self.begun(k) for k in session.PARTS], [1, 1, 1, 2])                      # a mistake: again; a normal end: not
            helper = a.running["legion_session"][0].pid
            put(self.conf, "2"); os.utime(self.conf, (1, 1)); a.step(); self.assertEqual(self.begun("legion_session"), 2)
            left = subprocess.run(["ps", "-eo", "pgid=,stat="], capture_output=True, text=True).stdout.splitlines()
            self.assertFalse([l for l in left if l.split()[0] == str(helper) and "Z" not in l])          # its helpers went too
            session.set_part("lenovo_keys", False); a.step(); self.assertNotIn("lenovo_keys", a.running)
            a.stop(*list(a.running)); self.assertFalse(a.running)
            b = agent.Agent(False); b.step(); self.assertEqual(list(b.running), ["auto_close"]); b.stop("auto_close")      # another laptop


class Desk(LegionBase):
    def setUp(self):
        super().setUp()
        from checkup import pacdb
        self.real, self.ran, self.replies = (desk.run, pacdb.checkupdates, pacdb._run), [], {}
        # a reply for the command and its first argument wins over one for the command alone
        reply = lambda c: self.replies.get(tuple(c[:2]), self.replies.get(c[0], (0, "", "")))
        desk.run = lambda *c, **k: (self.ran.append(c), subprocess.CompletedProcess(c, *reply(c)))[1]
        pacdb._run = lambda c, timeout=60: (self.ran.append(tuple(c)), reply(c))[1]
        pacdb.checkupdates = lambda: self.replies.get("checkupdates", (2, "", ""))

    def tearDown(self):
        from checkup import pacdb
        desk.run, pacdb.checkupdates, pacdb._run = self.real
        super().tearDown()

    def test_screen(self):
        size = dict(width=2560, height=1600)
        modes = [dict(id="1", refreshRate=240.0, size=size), dict(id="2", refreshRate=60.001, size=size), dict(id="3", refreshRate=60, size=dict(width=1920, height=1200))]
        outs = [dict(name="HDMI-A-1", enabled=True), dict(name="eDP-1", enabled=True, currentModeId="1", modes=modes, vrrPolicy=2)]
        self.replies["kscreen-doctor"] = (0, json.dumps(dict(outputs=outs)), "")
        self.assertIn("240 Hz (offers 60, 240), adaptive refresh rate: automatic", self.run_cli("screen")[1])
        self.assertEqual(self.run_cli("screen", "rate", "60")[0], 0); self.assertEqual(self.ran[-1], ("kscreen-doctor", "output.eDP-1.mode.2"))
        self.assertEqual(self.run_cli("screen", "vrr", "never")[0], 0); self.assertEqual(self.ran[-1], ("kscreen-doctor", "output.eDP-1.vrrpolicy.never"))
        self.assertEqual(self.run_cli("screen", "rate", "165")[0], 1)
        del outs[1]["vrrPolicy"]; self.replies["kscreen-doctor"] = (0, json.dumps(dict(outputs=outs)), "")
        self.assertEqual(self.run_cli("screen", "vrr", "always")[0], 1)
        self.replies["kscreen-doctor"] = (127, "", "x"); self.assertIn("kscreen", self.run_cli("screen")[1])

    def test_updates(self):
        self.replies["checkupdates"] = (0, "mesa 1-1 -> 2-1\nlinux 3 -> 4\n", "")
        self.assertIn("mesa 1-1 -> 2-1", self.run_cli("updates")[1])
        self.replies["checkupdates"] = (2, "", ""); self.assertIn("up to date", self.run_cli("updates")[1])
        self.replies["checkupdates"] = (1, "", "==> ERROR: Cannot fetch updates"); self.assertEqual(self.run_cli("updates")[0], 1)
        old, desk.PACMAN_LOG = desk.PACMAN_LOG, f"{TMP}/pacman.log"
        put(desk.PACMAN_LOG, "[2026-12-13T10:00:00-0500] [ALPM] upgraded a (1 -> 2)\n[2026-12-20T10:00:00-0500] [ALPM] upgraded b (1 -> 2)\n[2026-12-20T10:00:01-0500] [ALPM] installed c (1)\n[2026-12-20T10:00:02-0500] [ALPM] upgraded d (1 -> 2)")
        self.assertEqual(desk.history(), [dict(date="2026-12-20", count=2, names=["b", "d"]), dict(date="2026-12-13", count=1, names=["a"])])
        desk.PACMAN_LOG = old

    def test_update_tells_the_reminders(self):
        state, runtime = f"{TMP}/state", f"{TMP}/runtime"
        old = desk.STATES, desk.UPDATED, desk.CACHY, desk.shutil.which, os.environ.get("XDG_RUNTIME_DIR")
        have = {"konsole", "cachy-update", "plasma-discover", "paru"}
        desk.STATES, desk.UPDATED, desk.CACHY = state, f"{state}/computer-manager/updated", f"{state}/arch-update"
        desk.shutil.which = lambda t: t if t in have else None
        os.environ["XDG_RUNTIME_DIR"] = runtime
        stamp, ran = f"{state}/legion-session/last-update", lambda word: [c for c in self.ran if word in " ".join(c)]
        try:
            put(stamp, "5"); put(f"{runtime}/arch-update/notif_param", "42\n"); put(f"{state}/arch-update/last_updates_check", "mesa 1 -> 2\n")
            # cancelled: updates are left, so nothing counts as done and the notification stays
            self.replies["checkupdates"] = (0, "mesa 1 -> 2\n", "")
            self.assertIn("1 updates are still waiting", self.run_cli("updated", "1")[1])
            self.assertEqual(open(stamp).read().strip(), "5"); self.assertFalse(ran("CloseNotification")); self.assertTrue(ran("--check"))
            # no answer from the servers: only a finished update counts
            self.replies["checkupdates"] = (1, "", "no network")
            self.run_cli("updated", "1"); self.assertEqual(open(stamp).read().strip(), "5")
            # everything installed; a package you hold back doesn't count
            self.replies["checkupdates"] = (0, "linux 3 -> 4 [ignored]\n", ""); put(f"{state}/arch-update/last_updates_check", "")
            out = self.run_cli("updated", "0")[1]
            self.assertIn("weekly reminder, Cachy-Update, KDE's update icon", out)
            self.assertGreater(int(open(stamp).read()), 5); self.assertGreater(desk.finished(), 5)
            self.assertEqual(ran("CloseNotification")[0][-1], "42"); self.assertTrue(ran("org.kde.discover.NotifyNotifier"))
            self.assertFalse(os.path.exists(f"{state}/msi-session"))
            # what Cachy-Update already found
            self.assertIsNone(desk.known())
            put(f"{state}/arch-update/last_updates_check_packages", "mesa 1 -> 2\n"); put(f"{state}/arch-update/last_updates_check_flatpak", "org.x.App\n")
            put(f"{state}/arch-update/last_updates_check_time", "1700000000\n2023\n")
            self.assertEqual(desk.known(), dict(time=1700000000, updates=[dict(name="mesa", old="1", new="2"), dict(name="org.x.App", old="", new="")]))
            # it installs with Cachy-Update if it's there, and always reports back
            self.run_cli("update"); self.assertIn("cachy-update; computerctl updated $?", " ".join(self.ran[-1]))
            self.assertIn("--property=ExecStopPost=computerctl updated 1", self.ran[-1])
            # no updater is required: it takes what's there, down to pacman
            self.assertEqual(desk.updaters(), ["Cachy-Update", "paru", "Discover", "pacman"])
            have.remove("cachy-update"); have.add("arch-update"); self.assertEqual(desk.update_command(), ("Arch-Update", "arch-update"))
            have.remove("arch-update"); self.assertIsNone(desk.known()); self.assertEqual(desk.update_command(), ("paru", "paru -Syu"))
            have.add("octopi-notifier"); out = self.run_cli("updated", "0")[1]
            self.assertIn("Octopi", out); self.assertNotIn("Cachy", out)
            have.clear(); have.update(("konsole", "flatpak")); self.run_cli("update")
            self.assertIn("sudo pacman -Syu && flatpak update; computerctl updated $?", " ".join(self.ran[-1]))
            self.assertEqual(desk.updaters(), ["Flatpak", "pacman"])
            # waiting updates come from every source
            have.add("yay"); self.replies.update(checkupdates=(0, "mesa 1 -> 2\n", ""), yay=(0, "foo-git r1 -> r2\nheld 1 -> 2 [ignored]\n", ""), flatpak=(0, "org.x.App\n", ""))
            self.assertEqual([u["name"] for u in desk.waiting()], ["mesa", "foo-git", "org.x.App"])
        finally:
            desk.STATES, desk.UPDATED, desk.CACHY, desk.shutil.which = old[:4]
            os.environ.pop("XDG_RUNTIME_DIR") if old[4] is None else os.environ.update(XDG_RUNTIME_DIR=old[4])

    def test_leftovers(self):
        old = desk.CACHE, desk.MODULES, desk.shutil.which, os.environ.get("XDG_CONFIG_HOME")
        desk.CACHE, desk.MODULES, desk.shutil.which = f"{TMP}/pkg", f"{TMP}/modules", lambda t: t
        os.environ["XDG_CONFIG_HOME"] = f"{TMP}/conf"
        try:
            put(f"{TMP}/modules/{os.uname().release}/vmlinuz", ""); put(f"{TMP}/pkg/mesa-1-1-x86_64.pkg.tar.zst", "x" * 2900000)
            self.replies[("pacman", "-Qq")] = (0, "mesa\nmeson\n", "")          # what's installed
            self.assertIn("Nothing is left over", self.run_cli("leftovers")[1])
            self.assertIn(("pacman", "-Qq"), self.ran)
            # paccache's choice, built in: the newest 3 of what's installed stay, nothing of what's gone, by pacman's version order
            for v in ("2-1", "10-1", "1:0.1-1"):
                put(f"{TMP}/pkg/mesa-{v}-x86_64.pkg.tar.zst", "x")
            put(f"{TMP}/pkg/mesa-2-1-x86_64.pkg.tar.zst.sig", "s"); put(f"{TMP}/pkg/gone-1-1-any.pkg.tar.zst", "x")
            self.replies["pacman"] = (0, "meson\nninja\n", "")
            self.replies["flatpak"] = (0, "\n        ID    Branch  Op\n 1.     org.x.Platform  24  r\n\nProceed with these changes to the system installation? [Y/n]: n\n", "")
            os.unlink(f"{TMP}/modules/{os.uname().release}/vmlinuz")
            qs = {q["key"]: q for q in desk.leftovers()}
            self.assertEqual(list(qs), ["restart", "cache", "orphans", "flatpak"])
            self.assertIn("2 saved package files, 3 MB. The newest 3 versions", qs["cache"]["about"])
            self.assertEqual(desk.old_files(), ["gone-1-1-any.pkg.tar.zst", "mesa-1-1-x86_64.pkg.tar.zst"])
            self.assertEqual(qs["orphans"]["names"], ["meson", "ninja"]); self.assertEqual(qs["flatpak"]["names"], ["org.x.Platform"])
            self.assertFalse([c for c in self.ran if c[0] == "pkexec" or "-y" in c])                       # looking removes nothing
            # only exactly what was shown
            self.assertEqual(self.run_cli("clean", "orphans", "meson")[0], 1); self.assertFalse([c for c in self.ran if c[0] == "pkexec"])
            self.assertEqual(self.run_cli("clean", "orphans", "--json")[0], 1); self.assertFalse([c for c in self.ran if c[0] == "pkexec"])
            self.assertEqual(self.run_cli("clean", "orphans", "meson", "ninja")[0], 0)
            self.assertEqual(self.ran[-1], ("pkexec", "pacman", "-Rns", "--noconfirm", "--", "meson", "ninja"))
            put(f"{TMP}/conf/arch-update/arch-update.conf", "#KeepOldPackages=9\nKeepOldPackages=2\n")
            self.assertEqual(self.run_cli("clean", "cache")[0], 0)
            self.assertEqual(self.ran[-1][:4], ("pkexec", "/usr/bin/rm", "-f", "--"))
            self.assertEqual(sorted(os.path.basename(f) for f in self.ran[-1][4:]),
                             ["gone-1-1-any.pkg.tar.zst", "mesa-1-1-x86_64.pkg.tar.zst", "mesa-2-1-x86_64.pkg.tar.zst", "mesa-2-1-x86_64.pkg.tar.zst.sig"])
            self.assertTrue(all(f.startswith(f"{TMP}/pkg/") for f in self.ran[-1][4:]))
            self.replies["pkexec"] = (126, "", ""); self.assertIn("cancelled", "".join(map(str, self.run_cli("clean", "cache"))))
            self.assertEqual(self.run_cli("clean", "everything")[0], 1)
        finally:
            desk.CACHE, desk.MODULES, desk.shutil.which = old[:3]
            os.environ.pop("XDG_CONFIG_HOME") if old[3] is None else os.environ.update(XDG_CONFIG_HOME=old[3])

    def test_own_updates_firmware_and_pacnew(self):
        old = desk.SOURCE, desk.VERSION_FILE, desk.ETC, desk.shutil.which
        desk.SOURCE, desk.VERSION_FILE, desk.ETC, desk.shutil.which = f"{TMP}/src", f"{TMP}/VERSION", f"{TMP}/etc", lambda t: t
        try:
            self.assertEqual(self.run_cli("self")[0], 1)                                             # no copy of the repository there
            os.makedirs(f"{TMP}/src/.git", exist_ok=True); put(f"{TMP}/VERSION", "0.9.3")
            self.replies["git"] = (0, "pkgver=0.10.0\n", ""); self.assertIn("0.10.0 is ready", self.run_cli("self")[1])
            put(f"{TMP}/VERSION", "0.10.0"); self.assertIn("newest", self.run_cli("self")[1])
            self.replies["git"] = (128, "", "fatal: could not read Username"); self.assertEqual(self.run_cli("self")[0], 1)
            self.run_cli("self", "update"); self.assertIn(f"-m checkup.pull {TMP}/src && makepkg -si", " ".join(self.ran[-1]))
            self.replies["fwupdmgr"] = (0, json.dumps({"Devices": [{"Name": "SSD", "Version": "1", "Releases": [{"Version": "2"}]}, {"Name": "x"}]}), "")
            self.assertIn("SSD: 1 -> 2", self.run_cli("firmware")[1])
            self.replies["fwupdmgr"] = (2, "", "No updates"); self.assertIn("No firmware updates", self.run_cli("firmware")[1])
            self.assertFalse([c for c in self.ran if c[0] == "fwupdmgr" and c[1] not in ("refresh", "get-updates")])
            put(f"{TMP}/etc/pacman.d/mirrorlist.pacnew", "x")
            q = [q for q in desk.leftovers() if q["key"] == "pacnew"][0]
            self.assertEqual((q["yes"], q["names"]), ("", [f"{TMP}/etc/pacman.d/mirrorlist.pacnew"]))
        finally:
            desk.SOURCE, desk.VERSION_FILE, desk.ETC, desk.shutil.which = old

    UNITS = ("app-org.mozilla.firefox@1f2e.service loaded active running x\napp-discord-4242.scope loaded active running x\napp-discord@autostart.service loaded active running x\n"
             "app-steam@ab.service loaded active running x\napp-org.kde.kdeconnect.daemon@autostart.service loaded active running x\napp-my\\\\x2dapp-77.scope loaded active running x\n")

    def test_auto_close(self):
        self.replies["systemctl"] = (0, self.UNITS.replace("\\\\", "\\"), "")
        self.assertEqual(sorted(desk.running_apps()), ["discord", "my-app", "org.mozilla.firefox"])
        self.assertEqual(self.run_cli("autoclose", "discord", "on")[0], 0); self.assertEqual(self.run_cli("autoclose", "gone", "on")[0], 0)
        self.assertIn("* discord\n", self.run_cli("autoclose")[1])
        self.assertEqual(desk.close_apps(), ["discord"])
        self.assertEqual(self.ran[-1], ("systemctl", "--user", "stop", "--no-block", "app-discord-4242.scope", "app-discord@autostart.service"))
        old, now = autoclose.games.steam_game, [7]
        autoclose.games.steam_game = lambda: now[0]
        try:
            self.ran.clear()
            with contextlib.redirect_stdout(io.StringIO()):
                g = autoclose.step(None); n = len(self.ran); g = autoclose.step(g)
            self.assertEqual((g, len(self.ran)), (7, n), "once for each game")
        finally:
            autoclose.games.steam_game = old
        self.assertEqual(self.run_cli("autoclose", "discord", "off")[0], 0); self.assertEqual(desk.close_list(), ["gone"])

    def test_auto_close_switch_works_on_any_laptop(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        for want in ("on", "off"):
            self.assertEqual(self.run_cli("set", "auto_close", want)[0], 0); self.assertEqual(self.on("auto_close"), want == "on")


class Macros(LegionBase):
    def test_commands(self):
        self.assertEqual(self.run_cli("macro", "set", "7", "29:1:0,46:1:90,46:0:60,29:0:40")[0], 0)
        m = cli.status()["macros"]
        self.assertEqual((m["when"], m["running"], m["keys"]["7"]), ("always", True, dict(events=[[29, 1, 0], [46, 1, 90], [46, 0, 60], [29, 0, 40]], repeat=1, waits=True)))
        self.assertEqual(self.run_cli("macro", "set", "0", "30:1:0,30:0:9", "3", "nowaits")[0], 0)
        self.assertIn("0: 1 key presses, 3 times", self.run_cli("macro")[1])
        self.assertEqual(self.run_cli("macro", "game")[0], 0); self.assertEqual(cli.status()["macros"]["when"], "game")
        self.run_cli("macro", "delete", "7"); self.run_cli("macro", "delete", "0"); self.assertFalse(cli.status()["macros"]["running"])
        for bad in (["set", "a", "30:1:0"], ["set", "1", "116:1:0"], ["set", "1", "30:2:0"], ["set", "1", "x"], ["set", "1", "30:1:0", "99"], ["sometimes"], ["delete", "4"]):
            self.assertEqual(self.run_cli("macro", *bad)[0], 1, bad)
        long = ",".join(["30:1:100,30:0:100"] * 200)
        self.assertEqual(self.run_cli("macro", "set", "1", long)[0], 0); self.assertEqual(self.run_cli("macro", "set", "1", long + ",30:1:0")[0], 1)

    def test_not_on_another_laptop(self):
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        self.assertIsNone(cli.status()["macros"]); self.assertEqual(self.run_cli("macro", "always")[0], 1)
        self.assertFalse(self.set("macros", dict(when="always", keys={}))["ok"])

    def test_the_keyboard(self):
        """The kernel's key table, and what comes out of the virtual keyboard."""
        table = {u: c for u, c in macro.PAD.values()}
        def ioctl(fd, nr, buf, mutate=False):
            code, usage = macro.struct.unpack_from("=I", buf, 4)[0], macro.struct.unpack_from("=I", buf, 8)[0]
            self.assertEqual((len(buf), buf[1]), (40, 4))
            if nr == macro.EVIOCGKEYCODE_V2: macro.struct.pack_into("=I", buf, 4, table[usage])
            else: table[usage] = code
        real, macro.fcntl.ioctl = macro.fcntl.ioctl, ioctl
        d = f"{SYS}/class/input/event4/device"
        put(f"{d}/id/vendor", "048d"); put(f"{d}/id/product", "c988"); put(f"{d}/capabilities/key", "7 ffffffffffffffff")
        shutil.rmtree(f"{TMP}/dev", ignore_errors=True); os.makedirs(f"{TMP}/dev/input"); os.mkfifo(f"{TMP}/dev/input/event4")
        keys = os.open(f"{TMP}/dev/input/event4", os.O_RDWR | os.O_NONBLOCK); r, w = os.pipe(); os.set_blocking(r, False)
        press = lambda code: os.write(keys, macro.EVENT.pack(0, 0, 1, code, 1) + macro.EVENT.pack(0, 0, 1, code, 0))
        def typed():
            try: data = os.read(r, 65536)
            except BlockingIOError: return []
            return [(c, v) for _, _, t, c, v in macro.EVENT.iter_unpack(data) if t == 1]
        old, macro.log = macro.log, lambda *a: None
        try:
            self.run_cli("macro", "set", "7", "30:1:0,30:0:5", "2"); self.run_cli("macro", "set", "3", "48:1:0,48:0:9000")
            s = macro.Service(macro.Typist(w))
            s.step(0.01)
            self.assertEqual(table[0x7005F], 0x297); self.assertEqual(table[0x7005B], 0x293); self.assertEqual(table[0x70062], 82, "0 has no macro")
            press(0x297); press(82); s.step(0.01); s.typist.thread.join(2)
            self.assertEqual(typed(), [(30, 1), (30, 0)] * 2)
            press(0x293); s.step(0.01); time.sleep(0.05); press(0x297); s.step(0.01)       # another macro key stops it, and B is let go
            self.assertEqual(typed(), [(48, 1), (48, 0)])
            self.run_cli("macro", "game"); s.step(0.01); self.assertEqual(table, {u: c for u, c in macro.PAD.values()})
            macro.steam_game, was = (lambda: 5), macro.steam_game
            s.step(0.01); self.assertEqual(table[0x7005F], 0x297); macro.steam_game = was
            s.close(); self.assertEqual(table, {u: c for u, c in macro.PAD.values()}, "every key gets its number back")
        finally:
            macro.fcntl.ioctl, macro.log = real, old
            for fd in (keys, r, w): os.close(fd)

    def test_same_codes_everywhere(self):
        for k, (usage, code) in macro.PAD.items():
            self.assertEqual(light.KEY_LIGHT[macro.MACRO[k]], light.KEY_LIGHT[code], "a macro key still lights up")
        self.assertEqual({k: u & 0xFF for k, (u, c) in macro.PAD.items()}, dict(zip("1234567890", range(0x59, 0x63))))


def make_vault(packed=True):
    """A table like the V14's, with invented numbers' layout but the same modes. (Lenovo's own isn't in this repo.)"""
    num = lambda v: struct.pack("<IQ", 4, v)
    txt = lambda t: struct.pack("<IQ", 8, len(t) + 1) + t.encode() + b"\0"
    modes = [(1, "Stop", 6, 4, 15, 30, "odv4"), (12, "Fast i7", 26, 20, 51, 6, "odv8"), (41, "Fast i5", 25, 20, 51, 6, "odv8"),
             (33, "Quiet", 16, 12, 29, 8, "odv9"), (39, "Normal", 18, 16, 45, 8, "odv0")]
    apat = num(2) + b"".join(num(i) + txt(n) + txt("CPU") + num(9) + txt(k) + txt(str(v)) for i, n, hi, lo, p2, tcc, tab in modes
                             for k, v in (("PSVT", tab.upper()), ("PL1MAX", hi * 1000), ("PL1MIN", lo * 1000),
                                          ("PL2PowerLimit", p2 * 1000), ("TccOffset", tcc)))
    def rule(target, *conds):
        conds = [*conds, (1, 1)]                         # ends with a filler, as the real one does
        out = num(target) + num(len(conds))
        for n, (kind, want) in enumerate(conds):
            out += num(kind) + txt("X") + num(14) + num(1) + (num(want) if kind != 1 else txt("1")) + (num(1) if n < len(conds) - 1 else b"")
        return out
    apct = num(2) + rule(1, (23, 1)) + rule(12, (4098, 1), (4105, 6)) + rule(41, (4098, 1), (4105, 4)) + rule(33, (4099, 1)) + rule(39, (19, 1))
    trip = lambda sen, kelvin: txt("CPU") + txt("\\\\X." + sen) + num(1) + num(100) + num(kelvin) + num(9) + num(65536) + txt("MAX") + num(1000) + num(10) + num(20) + num(0)
    e = {"/features/x": b"\0" * 4, "/shared/export/apat": apat, "/shared/export/apct": apct}
    e.update({f"/shared/tables/psvt/{t}": num(2) + trip("SEN1", 3632) + trip("SEN2", 3162) for t in ("odv0", "odv4", "odv8", "odv9")})
    body = b"KEYS" + b"".join(struct.pack("<HII", 0xA0D8, 1, len(k) + 1) + k.encode() + b"\0" + struct.pack("<II", 7, len(v)) + v for k, v in e.items())
    head = lambda flags: struct.pack("<HHII", 0x1FE5, 148, 2 << 24, flags) + b"\0" * 136
    plain = head(0) + body
    return head(0x40000000) + lzma.compress(plain, format=lzma.FORMAT_ALONE) if packed else plain


class PowerLimits(Base):
    """V14 G5: Lenovo's table from the BIOS, applied by the service itself."""
    def setUp(self):
        super().setUp()
        shutil.rmtree(LEGION); shutil.rmtree(GPU)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL"); put(f"{SYS}/class/dmi/id/product_name", "83HD")
        self.dev = f"{SYS}/bus/platform/devices/INTC10A0:00"
        for n in range(23):
            put(f"{self.dev}/odvp{n}", int(n == 0))
        self.vault(make_vault())
        self.rapl = f"{SYS}/class/powercap/intel-rapl-mmio:0"
        for n, name, w in ((0, "long_term", 18), (1, "short_term", 40)):
            put(f"{self.rapl}/constraint_{n}_name", name); put(f"{self.rapl}/constraint_{n}_power_limit_uw", w * 1000000)
        self.tcc = f"{SYS}/class/thermal/cooling_device3/cur_state"
        put(f"{SYS}/class/thermal/cooling_device3/type", "TCC Offset"); put(self.tcc, 3)
        for n, t in ((1, 50000), (2, 35000)):
            put(f"{SYS}/class/thermal/thermal_zone{n}/type", f"SEN{n}"); put(f"{SYS}/class/thermal/thermal_zone{n}/temp", t)
        daemon.CPUINFO = f"{TMP}/cpuinfo"
        put(daemon.CPUINFO, "model name\t: 13th Gen Intel(R) Core(TM) i7-13620H")
        self.old, hw.THERMALD = hw.THERMALD, f"{TMP}/thermald.service"
        put(f"{TMP}/systemctl", FAKE_SYSTEMCTL); os.chmod(f"{TMP}/systemctl", 0o755)
        for f in ("systemctl.log", "thermald.service"):
            if os.path.exists(f"{TMP}/{f}"):
                os.unlink(f"{TMP}/{f}")
        self.s = daemon.Service()
        self.s.limits_at_start()
        self.now = 1000.0
        if self.s.keeper:
            self.s.keeper.clock = lambda: self.now

    def tearDown(self):
        hw.THERMALD = self.old
        super().tearDown()

    def vault(self, data):
        os.makedirs(self.dev, exist_ok=True)
        with open(f"{self.dev}/data_vault", "wb") as f:
            f.write(data)

    def mode(self, *flags):
        for n in (4, 8, 9):
            put(f"{self.dev}/odvp{n}", int(n in flags))

    def step(self, seconds=2):
        self.now += seconds
        self.s.limits_step()
        return self.limits_now()

    def limits_now(self):
        return tuple(int(get(f"{self.rapl}/constraint_{n}_power_limit_uw")) // 1000000 for n in (0, 1)) + (int(get(self.tcc)),)

    def lim(self):
        return self.s.status()["switches"]["power_limits"]

    def ask(self, on):
        return self.s.answer(json.dumps({"cmd": "set", "key": "power_limits", "value": on}))

    def test_every_mode(self):
        self.assertEqual(self.lim(), {"available": True, "on": True, "watts": 18, "range": [16, 18], "problem": ""})
        for flags, want in (((8,), (26, 51, 6)), ((), (18, 45, 8)), ((9,), (16, 29, 8)), ((8,), (26, 51, 6)), ((4, 8), (6, 15, 30))):
            self.mode(*flags)
            self.assertEqual(self.step(), want)      # odvp15 is 0 all along: Performance works after Balanced

    def test_other_processor(self):
        self.s.limits_off()
        put(daemon.CPUINFO, "model name\t: 13th Gen Intel(R) Core(TM) i5-13420H")
        self.s.limits_on(); self.mode(8)
        self.assertEqual(self.step()[0], 25)
        self.s.limits_off(); put(daemon.CPUINFO, "model name\t: Something else")
        self.assertFalse(self.lim()["available"])

    def test_warm_laptop(self):
        self.mode(8); self.step()
        skin = f"{SYS}/class/thermal/thermal_zone2/temp"
        put(skin, 44000)
        self.assertEqual([self.step(10)[0] for _ in range(9)], [25, 24, 23, 22, 21, 20, 20, 20, 20])
        self.assertEqual(self.step(2)[0], 20)
        put(skin, 42000); self.assertEqual(self.step(10)[0], 20)        # not 2 degrees cooler yet
        put(skin, 40000); self.assertEqual([self.step(10)[0] for _ in range(7)], [21, 22, 23, 24, 25, 26, 26])
        put(skin, -5000); self.assertEqual(self.step(10)[0], 20)        # nonsense: the cautious end
        shutil.rmtree(os.path.dirname(skin)); self.assertEqual(self.step(10)[0], 20)

    def test_puts_everything_back(self):
        self.mode(8); self.step()
        self.assertEqual(self.ask(False), {"ok": True})
        self.assertEqual(self.limits_now(), (18, 40, 3))
        self.s = daemon.Service(); self.s.limits_at_start()
        self.assertFalse(self.lim()["on"])                              # stays off after a restart
        self.assertEqual(self.ask(True), {"ok": True})
        self.assertEqual(self.limits_now(), (26, 51, 6))
        crashed = daemon.Service(); crashed.limits_at_start()           # a second start after a crash
        crashed.limits_off()
        self.assertEqual(self.limits_now(), (18, 40, 3))

    def test_firmware_changes_it_back(self):
        put(f"{self.rapl}/constraint_0_power_limit_uw", 9000000)
        self.assertEqual(self.step()[0], 18)

    def test_thermald_goes(self):
        self.s.limits_off()
        put(hw.THERMALD, ""); os.makedirs(f"{SYS}/fs/cgroup/system.slice/thermald.service")
        self.s.limits_on()
        self.assertIn("disable --now thermald.service", get(f"{TMP}/systemctl.log"))

    def test_strange_table(self):
        import limits
        good = make_vault(False)
        self.assertEqual(limits.read_vault(good), limits.read_vault(make_vault()))
        for bad in (b"", b"x" * 400, good[:900], good.replace(b"apat", b"apax"), good.replace(b"26000", b"26x00"), make_vault()[:-60]):
            with self.assertRaises(limits.BadVault):
                limits.read_vault(bad)
        self.assertEqual(max(t.pl1_max for t in limits.read_vault(good.replace(b"26000", b"99000"))["targets"].values()), 35000)
        self.s.limits_off(); before = self.limits_now()
        self.vault(b"x" * 400)
        self.assertFalse(self.ask(True)["ok"])
        self.assertEqual((self.limits_now(), self.lim()["on"]), (before, False))
        self.assertIn("vault", self.lim()["problem"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.show(self.s.status())
        self.assertIn("aren't in use", out.getvalue())

    def test_gives_up_cleanly(self):
        self.mode(8); self.step()
        for n in range(23):
            os.unlink(f"{self.dev}/odvp{n}")
        for _ in range(daemon.LIMITS_TRIES):
            self.assertTrue(self.s.keeper)
            self.step()
        self.assertIsNone(self.s.keeper)
        self.assertEqual(self.limits_now(), (18, 40, 3))

    def test_never_elsewhere(self):
        self.s.limits_off()
        for version, kind in (("Legion Pro 7 16IRX8H", "82WQ"), ("Legion Pro 7 16IRX8H", "83HD"), ("Lenovo V15", "83XX")):
            put(f"{SYS}/class/dmi/id/product_version", version); put(f"{SYS}/class/dmi/id/product_name", kind)
            s = daemon.Service(); s.limits_at_start()
            self.assertIsNone(s.keeper)
            self.assertFalse(s.status()["switches"]["power_limits"]["available"])
            self.assertFalse(s.answer(json.dumps({"cmd": "set", "key": "power_limits", "value": True}))["ok"])
        self.assertEqual(self.limits_now(), (18, 40, 3))


class Legion9i(LegionBase):
    """The Legion 9i 18IAX10 (83EY): a Legion, but none of what was measured on the 16IRX8H. The RTX is on bus 2 and the sound chip on
    bus 80, as in its smaller sibling. The driver files are the 16IRX8H's, so this shows what would happen if they were all there."""
    PACTL = """#!/bin/sh
echo "$*" >> LOG
case "$*" in
  "list short cards") cat CARDS ;;
  "list short sinks") cat SINKS ;;
  "list short sources") cat SOURCES ;;
esac"""

    def setUp(self):
        super().setUp()
        put(f"{SYS}/class/dmi/id/product_version", "Legion 9 18IAX10"); put(f"{SYS}/class/dmi/id/product_name", "83EY")
        shutil.rmtree(GPU)
        put(f"{SYS}/bus/pci/devices/0000:01:00.0/vendor", "0x144d"); put(f"{SYS}/bus/pci/devices/0000:01:00.0/class", "0x010802")    # an SSD
        for n, v in {"vendor": "0x10de", "class": "0x030000", "power/runtime_status": "active"}.items():
            put(f"{SYS}/bus/pci/devices/0000:02:00.0/{n}", v)
        put(f"{SYS}/bus/pci/devices/0000:02:00.1/vendor", "0x10de"); put(f"{SYS}/bus/pci/devices/0000:02:00.1/class", "0x040300")
        self.writes = []
        hw.wr = daemon.wr = lambda p, v: (self.writes.append(os.path.relpath(p, SYS)), firmware(p, v))
        self.s = daemon.Service()

    def test_status(self):
        st = cli.status()
        self.assertEqual((st["laptop"]["name"], st["laptop"]["legion"], st["laptop"]["tuned"]), ("Legion 9 18IAX10", True, False))
        self.assertEqual(st["modes"], ["quiet", "balanced", "performance"])
        self.assertEqual((st["rtx"], st["sensors"]["cpu_temp"], st["sensors"]["gpu_temp"], len(st["sensors"]["fans"])), ("active", 51, 44, 2))
        sw = st["switches"]
        for k in ("legion_power", "keyboard_light", "fan_full"):
            self.assertFalse(sw[k]["available"], k)
        for k in ("legion_session", "lenovo_keys", "camera", "rtx_audio", "keyboard_filter", "charge_limit"):
            self.assertTrue(sw[k]["available"], k)
        self.assertIsNone(st["macros"]); self.assertFalse(st["graphics"]["available"]); self.assertNotIn("light", st)
        self.assertEqual(self.s.answer(b'{"cmd": "tuning"}'), {"ok": True, "available": False})
        out = self.run_cli("status")[1]
        self.assertIn("Legion 9 18IAX10", out); self.assertNotIn("Power automation", out)

    def test_the_other_ones_things_are_refused(self):
        for key, value in (("mode", "custom"), ("graphics", "discrete"), ("fan_full", True), ("legion_power", True), ("macros", macros.EMPTY), ("tuning", {"on": True})):
            self.assertFalse(self.set(key, value)["ok"], key)
        self.assertFalse(self.s.answer(json.dumps({"cmd": "automation", "name": "RED_PL1", "value": 125}))["ok"])
        for words in (("set", "keyboard_light", "on"), ("light",), ("macro", "always"), ("automation", "RED_PL1", "125")):
            rc, out = self.run_cli(*words)
            self.assertEqual(rc, 1, words); self.assertIn("only for the Legion Pro 7 16IRX8H", out, words)
        self.assertIn("Nothing to do", self.run_cli("transfer")[1])
        self.assertEqual({x["group"] for x in json.loads(self.run_cli("automation", "--json")[1])["settings"]}, {"session"})
        self.assertEqual(self.writes, [])

    def test_only_the_mode_is_written(self):
        self.assertFalse(self.s.power.available() or self.s.power.on() or self.s.tuner.busy())
        for mode in ("performance", "quiet", "balanced"):
            self.ok("mode", mode)
        self.assertEqual({os.path.basename(w) for w in self.writes}, {"powermode"})
        put(f"{SYS}/class/power_supply/ACAD/online", 0)
        self.assertIn("charger", self.set("mode", "performance")["error"])

    def test_session_without_the_lights(self):
        old, wait = dict(session.PARTS), ["sleep", "60"]
        session.PARTS.update(legion_session=(wait, True, True, None), keyboard_light=(wait, True, False, None), lenovo_keys=(wait, True, False, None))
        try:
            for k in ("legion_session", "keyboard_light", "lenovo_keys"):            # as in a settings file brought from the 16IRX8H
                session.set_part(k, True)
            with contextlib.redirect_stdout(io.StringIO()):
                for tuned, want in ((False, ["legion_session", "lenovo_keys"]), (True, ["keyboard_light", "legion_session", "lenovo_keys"])):
                    a = agent.Agent(True, tuned); a.step()
                    self.assertEqual(sorted(a.running), want); a.stop(*list(a.running))
        finally:
            session.PARTS.update(old)

    def names(self, model, conf="", **files):
        """The names legion-session ends up with, and what it asked PipeWire"""
        t = f"{TMP}/names"
        tool = self.PACTL.replace("LOG", f"{t}/log")
        for n in ("cards", "sinks", "sources"):
            put(f"{t}/{n}", files.get(n, "")); tool = tool.replace(n.upper(), f"{t}/{n}")
        put(f"{t}/dmi", model); put(f"{t}/log", ""); put(f"{t}/bin/pactl", tool); os.chmod(f"{t}/bin/pactl", 0o755)
        put(f"{t}/home/.config/computer-manager/legion-session.conf", conf)
        os.makedirs(f"{t}/lib", exist_ok=True); shutil.copy(f"{APP}/legion/other-legion", f"{t}/lib")
        put(f"{t}/lib/head", get(f"{APP}/legion/legion-session").split("\nSTATE=")[0] + '\nprintf "%s\\n" "$PCI" "$CARD" "$SPEAKERS" "$BUILTIN_MIC" "$HDMI_KEY"')
        r = subprocess.run(["bash", f"{t}/lib/head"], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, HOME=f"{t}/home", XDG_STATE_HOME=f"{t}/state", COMPUTER_MANAGER_DMI=f"{t}/dmi", COMPUTER_MANAGER_SYS=SYS,
                                    COMPUTER_MANAGER_TRIES="1", PATH=f"{t}/bin:{os.environ['PATH']}"))
        self.assertEqual(r.stderr, "")
        return r.stdout.split(), get(f"{t}/log")

    def test_sound_names(self):
        shutil.rmtree(f"{TMP}/names", ignore_errors=True)
        me, chip, nv = "Legion 9 18IAX10", "pci-0000_80_1f.3", "pci-0000_02_00.1"
        cards = f"50\talsa_card.{nv}\talsa\n51\talsa_card.{chip}\talsa"
        got, _ = self.names(me, cards=cards, sinks=f"1\talsa_output.{nv}.hdmi-stereo\tx\n2\talsa_output.{chip}.analog-stereo\tx",
                            sources=f"3\talsa_output.{chip}.analog-stereo.monitor\tx\n4\talsa_input.{chip}.analog-stereo\tx")
        plain = [chip, f"alsa_card.{chip}", f"alsa_output.{chip}.analog-stereo", f"alsa_input.{chip}.analog-stereo", nv]
        self.assertEqual(got, plain)
        sof = chip + "-platform-skl_hda_dsp_generic"                                              # with the other driver the names are different
        sinks = [f"1\talsa_output.{sof}.HiFi__HDMI1__sink\tx", f"2\talsa_output.{sof}.HiFi__Headphones__sink\tx", f"3\talsa_output.{sof}.HiFi__Speaker__sink\tx"]
        rest = dict(cards=f"51\talsa_card.{sof}\talsa", sources=f"4\talsa_input.{sof}.HiFi__Mic2__source\tx\n5\talsa_input.{sof}.HiFi__Mic1__source\tx")
        want = [f"alsa_output.{sof}.HiFi__Speaker__sink", f"alsa_input.{sof}.HiFi__Mic1__source"]
        self.assertEqual(self.names(me, sinks="\n".join(sinks), **rest)[0][2:4], want)
        self.assertEqual(self.names(me, sinks="\n".join(sinks[:2]), **rest)[0][2:4], want)        # headphones in at login: as last time
        self.assertEqual(self.names(me, conf='SPEAKERS="mine"', cards=cards)[0][2], "mine")       # your own settings win

    def test_sound_names_on_the_16irx8h(self):
        chip = "pci-0000_00_1f.3"
        got, asked = self.names("Legion Pro 7 16IRX8H", cards="51\talsa_card.pci-0000_80_1f.3\talsa")
        self.assertEqual(got, [chip, f"alsa_card.{chip}", f"alsa_output.{chip}.analog-stereo", f"alsa_input.{chip}.analog-stereo", "pci-0000_01_00.1"])
        self.assertEqual(asked, "")                                                                # nothing is looked up there

    def test_rtx_audio_finds_the_card(self):
        tool = get(f"{APP}/legion/rtx-hdmi-audio").replace("/sys/", f"{SYS}/").replace("/etc/rtx-hdmi-audio", f"{TMP}/root/flag")
        put(f"{TMP}/rtx-tool", tool); os.chmod(f"{TMP}/rtx-tool", 0o755)
        for n in (1, 2):
            put(f"{SYS}/bus/pci/devices/0000:0{n}:00.1/remove", "")
        self.assertEqual(subprocess.run([f"{TMP}/rtx-tool", "off"], capture_output=True).returncode, 0)
        self.assertEqual([get(f"{SYS}/bus/pci/devices/0000:0{n}:00.1/remove") for n in (1, 2)], ["", "1"])

    def test_which_legion(self):
        for version, kind, legion, tuned in (("Legion Pro 7 16IRX8H", "82WQ", True, True), ("Legion Pro 7 16IRX8H", "", True, True), ("Legion Pro 7", "82WQ", True, True),
                                             ("Legion 9 18IAX10", "83EY", True, False), ("Legion Pro 7 16IAX10H", "83F5", True, False), ("Lenovo V14 G5 IRL", "83HD", False, False)):
            put(f"{SYS}/class/dmi/id/product_version", version); put(f"{SYS}/class/dmi/id/product_name", kind)
            m = hw.Laptop().model()
            self.assertEqual((m["legion"], m["tuned"]), (legion, tuned), version)


class KdePowerProfile(Base):
    """power-profiles-daemon follows the mode on other laptops; on a Legion that's legion-system's job."""
    def setUp(self):
        super().setUp()
        self.log = f"{TMP}/ppctl.log"
        self.old, hw.PPCTL = hw.PPCTL, f"{TMP}/powerprofilesctl"
        put(hw.PPCTL, f'#!/bin/sh\necho "$@" >> {self.log}')
        os.chmod(hw.PPCTL, 0o755)

    def tearDown(self):
        hw.PPCTL = self.old
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self.log)
        super().tearDown()

    def test_v14(self):
        shutil.rmtree(LEGION)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        for m in ("quiet", "performance", "balanced"):
            self.ok("mode", m)
        self.assertEqual(get(self.log).split("\n"), ["set power-saver", "set performance", "set balanced"])

    def test_v14_mode_still_changes_if_kde_cant_follow(self):
        shutil.rmtree(LEGION)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        put(hw.PPCTL, "#!/bin/sh\necho no daemon >&2; exit 1")
        self.ok("mode", "performance")
        self.assertEqual(get(f"{SYS}/firmware/acpi/platform_profile"), "performance")

    def test_legion_is_left_to_legion_system(self):
        self.ok("mode", "performance")
        self.assertFalse(os.path.exists(self.log))


class Fans(Base):
    def test_full_speed_goes_to_custom_and_back(self):
        self.ok("fan_full", True)
        self.assertEqual((get(f"{LEGION}/powermode"), get(f"{LEGION}/fan_fullspeed"), get(f"{LEGION}/fan_unlock")), ("255", "1", "1"))
        self.assertTrue(os.path.exists(daemon.HOLD))
        self.assertEqual(self.s.status()["switches"]["fan_full"]["returns_to"], "balanced")
        self.ok("fan_full", False)
        self.assertEqual((get(f"{LEGION}/powermode"), get(f"{LEGION}/fan_fullspeed"), get(f"{LEGION}/fan_unlock")), ("2", "0", "0"))
        self.assertFalse(os.path.exists(daemon.HOLD))

    def test_put_back_if_something_undoes_it(self):
        self.ok("fan_full", True)
        put(f"{LEGION}/fan_fullspeed", 0)
        self.s.hold_step()
        self.assertEqual(get(f"{LEGION}/fan_fullspeed"), "1")

    def test_fn_q_ends_it_and_keeps_the_new_mode(self):
        self.ok("fan_full", True)
        put(f"{LEGION}/powermode", 3)
        self.s.hold_step()
        self.assertIsNone(self.s.hold)
        self.assertEqual((get(f"{LEGION}/powermode"), get(f"{LEGION}/fan_fullspeed")), ("3", "0"))

    def test_choosing_a_mode_ends_it(self):
        self.ok("fan_full", True)
        self.ok("mode", "quiet")
        self.assertFalse(os.path.exists(daemon.HOLD))
        self.assertEqual(get(f"{LEGION}/powermode"), "1")

    def test_a_failure_leaves_nothing_behind(self):
        def refuse(p, v):
            if p.endswith("fan_fullspeed") and int(v):
                raise OSError(5, "Input/output error")
            firmware(p, v)
        hw.wr = daemon.wr = refuse
        self.assertFalse(self.set("fan_full", True)["ok"])
        self.assertEqual(get(f"{LEGION}/powermode"), "2")
        self.assertFalse(os.path.exists(daemon.HOLD))

    def test_carries_on_after_a_crash(self):
        self.ok("fan_full", True)
        again = daemon.Service()
        self.assertEqual(again.hold["mode"], "balanced")


class Rtx(Base):
    def test_status_only_reads_safe_things_of_the_card(self):
        self.reads.clear()
        self.s.status()
        self.assertTrue(self.reads)
        for p in self.reads:
            self.assertNotIn("notify_dgpu", p)
            if "/bus/pci/" in p:
                self.assertIn(p.split("0000:01:00.0/")[1], hw.RTX_SAFE)
        self.assertFalse([p for p in self.reads if p.endswith("temp2_input")], "asleep: no GPU temperature")

    def test_unsafe_reads_are_refused(self):
        for p in (f"{GPU}/config", f"{GPU}/current_link_speed", f"{LEGION}/notify_dgpu", f"{SYS}/bus/pci/drivers/nvidia/x"):
            with self.assertRaises(PermissionError):
                self.real_rd(p)

    def test_gpu_temperature_when_awake(self):
        put(f"{GPU}/power/runtime_status", "active")
        self.assertEqual(self.s.status()["sensors"]["gpu_temp"], 44)

    def test_graphics_mode_is_read_once(self):
        for _ in range(3):
            self.s.status()
        self.assertEqual(len([p for p in self.reads if p.endswith("/gsync")]), 1)

    def test_no_nvidia_tools_in_the_code(self):
        for f in ("computerctld", "computerctl", "hw.py"):
            with open(os.path.join(APP, f)) as fh:
                self.assertNotIn("nvidia-smi", fh.read())

    def test_check_finds_a_read_that_wakes_it(self):
        inner = hw.rd
        def waking(p):
            if p.endswith("/overdrive"):
                put(f"{GPU}/power/runtime_status", "active")
                threading.Timer(0.3, put, (f"{GPU}/power/runtime_status", "suspended")).start()
            return inner(p)
        hw.rd = waking
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.check(pause=0.02), 1)
        self.assertIn("1 read(s) woke", out.getvalue())
        hw.rd = inner
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.check(pause=0), 0)


class Socket(Base):
    def test_over_the_socket(self):
        real_signal, daemon.signal.signal = daemon.signal.signal, lambda *a: None      # not the main thread
        real_fd, daemon.signal.set_wakeup_fd = daemon.signal.set_wakeup_fd, lambda fd: None
        t = threading.Thread(target=self.s.run, daemon=True)
        t.start()
        try:
            for _ in range(100):
                if os.path.exists(daemon.SOCK) and cli.ask({"cmd": "status"})["service"] == "running":
                    break
                time.sleep(0.01)
            self.assertEqual(os.stat(daemon.SOCK).st_mode & 0o777, 0o660)
            self.assertEqual(cli.ask({"cmd": "status"})["service"], "running")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["set", "fan_full", "on"]), 0)
                self.assertEqual(cli.main(["status"]), 0)
            self.assertEqual(get(f"{LEGION}/fan_fullspeed"), "1")
            self.s.stop = True                                          # as SIGTERM does
            cli.ask({"cmd": "status"})
            t.join(5)
            self.assertFalse(t.is_alive())
            self.assertEqual((get(f"{LEGION}/fan_fullspeed"), get(f"{LEGION}/powermode")), ("0", "2"), "stopping lets the fans go")
        finally:
            daemon.signal.signal, daemon.signal.set_wakeup_fd = real_signal, real_fd
        self.assertEqual(cli.ask({"cmd": "status"})["service"], "not running")


class Check(Base):
    def test_no_rtx_talk_without_one(self):
        shutil.rmtree(LEGION); shutil.rmtree(GPU)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.check(), 0)
        self.assertNotIn("RTX", out.getvalue())
        self.assertIn("conservation_mode", out.getvalue())


class RemoveVantage(Base):
    def test_backs_up_and_removes(self):
        root = f"{TMP}/root"
        put(f"{root}/usr/lib/vantage/daemon/vantaged.py", "x")
        put(f"{root}/usr/local/sbin/vantage-gpu-patch", "x")
        put(f"{root}/usr/bin/other", "x")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["remove-vantage", "--dry-run"]), 0)
            self.assertTrue(os.path.exists(f"{root}/usr/lib/vantage"))
            self.assertEqual(cli.main(["remove-vantage"]), 0)
        self.assertFalse(os.path.exists(f"{root}/usr/lib/vantage"))
        self.assertFalse(os.path.exists(f"{root}/usr/local/sbin/vantage-gpu-patch"))
        self.assertTrue(os.path.exists(f"{root}/usr/bin/other"))
        import tarfile
        with tarfile.open(root + cli.BACKUP) as t:
            self.assertIn("usr/lib/vantage/daemon/vantaged.py", t.getnames())


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
