"""Laptop Control against a simulated laptop: a sysfs folder whose driver files behave like the 16IRX8H's (BIOS
KWCN): full-speed fans refused outside Custom mode. The service runs for real, over its socket. No root, no laptop."""
import contextlib, importlib.machinery, importlib.util, io, json, os, shutil, sys, tempfile, threading, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "app")
TMP = tempfile.mkdtemp(prefix="legion-test-")
os.environ.update(LAPTOP_CONTROL_SYS=f"{TMP}/sys", LAPTOP_CONTROL_RUN=f"{TMP}/run", LAPTOP_CONTROL_LIB=APP,
                  LAPTOP_CONTROL_ROOT=f"{TMP}/root", LAPTOP_CONTROL_STATE=f"{TMP}/state",
                  LAPTOP_CONTROL_HOME=f"{TMP}/home", LAPTOP_CONTROL_SYSTEMCTL=f"{TMP}/systemctl")
sys.path.insert(0, APP)
sys.dont_write_bytecode = True
import hw


def script(name):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(APP, name))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


daemon, cli, jobs = script("laptopctld"), script("laptopctl"), script("laptop-control-job")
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


class Settings(Base):
    def test_status(self):
        st = self.s.status()
        self.assertEqual((st["mode"], st["rtx"], st["graphics"]["mode"]), ("balanced", "suspended", "hybrid"))
        self.assertEqual({k: v["on"] for k, v in st["switches"].items()},
                         dict(charge_limit=True, rapid_charge=False, overdrive=True, fn_lock=False, win_lock=False,
                              touchpad=True, usb_charging=True, fan_full=False, power_limits=None, camera=True, rtx_audio=True, keyboard_filter=False))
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
        self.assertEqual({k for k, v in st["switches"].items() if v["available"]}, {"charge_limit", "fn_lock", "usb_charging"})
        self.assertEqual((st["laptop"]["legion"], st["rtx"], st["graphics"]["available"], st["sensors"]["cpu_temp"]),
                         (False, None, False, 51))
        for q in (dict(key="charge_limit", value=False), dict(key="mode", value="performance")):
            self.assertEqual(s.answer(json.dumps(dict(q, cmd="set"))), {"ok": True})
        self.assertEqual(get(f"{IDEAPAD}/conservation_mode"), "0")


FAKE_SYSTEMCTL = """#!/bin/bash
echo "$@" >> TMP/systemctl.log
user=; [ "$1" = --user ] && { user=1; shift; }
verb=$1; unit=${@: -1}; cg=TMP/sys/fs/cgroup/system.slice/$unit; wants=TMP/home/.config/systemd/user/graphical-session.target.wants
case "$verb$user" in
  enable|restart) mkdir -p $cg ;; disable) rm -rf $cg ;;
  enable1) mkdir -p $wants; ln -sf x $wants/$unit ;; disable1) rm -f $wants/$unit ;;
  is-enabled) [ -e TMP/old-filter-on ] ;;
  start) j=${unit#*@}; python3 -B TMP/runjob "${j%.service}" ;;
esac
""".replace("TMP", TMP)


class LegionExtras(Base):
    """Camera, RTX HDMI audio, keyboard filter, Lenovo keys: through the real daemon, job and CLI; systemctl is fake."""
    def setUp(self):
        super().setUp()
        put(f"{TMP}/systemctl", FAKE_SYSTEMCTL); os.chmod(f"{TMP}/systemctl", 0o755)
        root, lib = f"{TMP}/root", f"{TMP}/lib"
        shutil.rmtree(lib, ignore_errors=True)
        os.makedirs(f"{lib}/legion"); shutil.copy(f"{APP}/hw.py", lib)
        flags = {"webcam": (f"{root}/var/lib/webcam-switch/off", "off"), "rtx-hdmi-audio": (f"{root}/etc/rtx-hdmi-audio", "on")}
        for name, (flag, when) in flags.items():
            put(f"{lib}/legion/{name}", f'#!/bin/sh\nmkdir -p {os.path.dirname(flag)}; if [ $1 = {when} ]; then touch {flag}; else rm -f {flag}; fi')
            os.chmod(f"{lib}/legion/{name}", 0o755)
        put(f"{TMP}/runjob", f'import os, runpy\nos.environ["LAPTOP_CONTROL_LIB"] = "{lib}"\nrunpy.run_path("{APP}/laptop-control-job", run_name="__main__")')
        for f in ("systemctl.log", "old-filter-on"):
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

    def test_switches(self):
        self.assertTrue(self.on("rtx_audio"))            # never switched here: the kernel's normal state
        for key in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys"):
            for want in ("off", "on", "off"):
                rc, out = self.run_cli("set", key, want)
                self.assertEqual((key, rc, self.on(key)), (key, 0, want == "on"), out)

    def test_filter_time_keeps_other_options(self):
        put(hw.DEBOUNCE, '["--key", "B=125", "--ms", "45"]')
        self.run_cli("set", "keyboard_filter", "on")
        self.assertEqual(self.run_cli("filter-ms", "60")[0], 0)
        self.assertEqual(json.loads(get(hw.DEBOUNCE)), ["--ms", "60", "--key", "B=125"])
        self.assertEqual(cli.status()["switches"]["keyboard_filter"]["ms"], 60)
        self.assertIn("restart laptop-control-debounce.service", get(f"{TMP}/systemctl.log"))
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
        for key in ("camera", "rtx_audio", "keyboard_filter", "lenovo_keys"):
            self.assertFalse(st[key]["available"])
            self.assertEqual(self.run_cli("set", key, "off")[0], 1)
        self.assertFalse(self.s.answer('{"cmd": "transfer"}')["ok"])
        self.assertIn("Nothing to do", self.run_cli("transfer")[1])
        self.assertTrue(os.path.exists(f"{TMP}/root{jobs.OLD_UNIT}"))
        self.assertFalse(os.path.exists(f"{TMP}/systemctl.log"))


class PowerLimits(Base):
    """V14 G5: thermald applies Lenovo's limits, and the kernel can lose the CPU type they need."""
    def setUp(self):
        super().setUp()
        shutil.rmtree(LEGION); shutil.rmtree(GPU)
        put(f"{SYS}/class/dmi/id/product_version", "Lenovo V14 G5 IRL")
        put(f"{SYS}/class/dmi/id/product_name", "83HD")
        self.flag = f"{SYS}/bus/platform/devices/INTC10A0:00/odvp15"
        put(self.flag, 6)
        put(f"{SYS}/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw", 26000000)
        self.cg, self.log = f"{SYS}/fs/cgroup/system.slice/thermald.service", f"{TMP}/systemctl.log"
        self.old = hw.THERMALD, hw.SYSTEMCTL
        hw.THERMALD, hw.SYSTEMCTL = f"{TMP}/thermald.service", f"{TMP}/systemctl"
        put(hw.THERMALD, "")
        put(hw.SYSTEMCTL, f'#!/bin/sh\necho "$@" >> {self.log}\n[ $1 = enable ] && mkdir -p {self.cg} || rmdir {self.cg}')
        os.chmod(hw.SYSTEMCTL, 0o755)
        self.s = daemon.Service()

    def tearDown(self):
        hw.THERMALD, hw.SYSTEMCTL = self.old
        if os.path.exists(self.log):
            os.unlink(self.log)
        super().tearDown()

    def lim(self):
        return self.s.status()["switches"]["power_limits"]

    def ask(self, on):
        return self.s.answer(json.dumps({"cmd": "set", "key": "power_limits", "value": on}))

    def test_switch_and_first_time(self):
        self.assertEqual(self.lim(), {"available": True, "on": False, "watts": 26, "full": True})
        self.s.limits_first_time()
        self.assertTrue(self.lim()["on"])
        self.assertEqual(self.ask(False), {"ok": True})
        self.s.limits_first_time()                   # switched off by the user: stays off
        self.assertFalse(self.lim()["on"])
        self.assertEqual(self.ask(True), {"ok": True})
        self.assertEqual([l.split()[0] for l in get(self.log).splitlines()], ["enable", "disable", "enable"])

    def test_lost_cpu_type(self):
        put(self.flag, 0)
        self.assertIs(self.lim()["full"], False)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.show(self.s.status())
        self.assertIn("until you restart", out.getvalue())

    def test_not_installed(self):
        os.unlink(hw.THERMALD)
        self.s.limits_first_time()
        self.assertIn("pacman -S thermald", self.ask(True)["error"])
        self.assertFalse(os.path.exists(self.log))
        put(hw.THERMALD, "")
        self.s.limits_first_time()                   # tried again once it's there
        self.assertTrue(self.lim()["on"])

    def test_never_elsewhere(self):
        for version, kind in (("Legion Pro 7 16IRX8H", "82WQ"), ("Legion Pro 7 16IRX8H", "83HD"), ("Lenovo V15", "83XX")):
            put(f"{SYS}/class/dmi/id/product_version", version); put(f"{SYS}/class/dmi/id/product_name", kind)
            s = daemon.Service()
            s.limits_first_time()
            self.assertFalse(s.status()["switches"]["power_limits"]["available"])
            self.assertFalse(s.answer(json.dumps({"cmd": "set", "key": "power_limits", "value": True}))["ok"])
        self.assertFalse(os.path.exists(self.log))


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
        for f in ("laptopctld", "laptopctl", "hw.py"):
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
                if os.path.exists(daemon.SOCK):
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
