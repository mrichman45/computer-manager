"""The tests built into Computer Manager instead of stress-ng, memtester, glmark2 and smartmontools:
app/native/cm-stress (built by make) and app/checkup/smart.py, with made-up drive answers."""
import os, struct, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "app")
STRESS = os.path.join(APP, "cm-stress")
sys.path.insert(0, APP)
from checkup import smart  # noqa: E402


def run(*args, timeout=60):
    return subprocess.run([STRESS, *args], capture_output=True, text=True, timeout=timeout)


@unittest.skipUnless(os.access(STRESS, os.X_OK), "run make build first")
class Stress(unittest.TestCase):
    def test_processor(self):
        r = run("cpu", "2", "2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("STATUS threads=2", r.stdout)
        self.assertRegex(r.stdout, r"RESULT ok rounds=[1-9]")
        self.assertNotIn("ERROR", r.stdout)

    def test_memory(self):
        r = run("mem", "16")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in ("Stuck Address", "Random Value", "Compare DIV", "Walking Zeroes", "16-bit Writes"):
            self.assertRegex(r.stdout, rf"{name} *: ok")
        self.assertIn("PROGRESS 100", r.stdout); self.assertTrue(r.stdout.rstrip().endswith("RESULT ok"))

    def test_stops_when_asked(self):
        p = subprocess.Popen([STRESS, "cpu", "300", "1"], stdout=subprocess.PIPE, text=True)
        self.assertTrue(p.stdout.readline().startswith("STATUS"))
        p.terminate()
        self.assertEqual(p.wait(timeout=10), 0)                      # stopped early is not an error
        p.stdout.close()

    def test_nothing_asked(self):
        self.assertEqual(run().returncode, 2)
        self.assertEqual(run("mem", "0").returncode, 2)

    def test_graphics_without_nvidia(self):
        r = run("gpu-info", "--nvidia")
        self.assertEqual(r.returncode, 2)                            # no NVIDIA card here: says so, wakes nothing
        r = run("gpu", "4", timeout=120)
        self.assertIn(r.returncode, (0, 2), r.stdout)                # 2 = no graphics at all on this computer
        if r.returncode == 0:
            self.assertRegex(r.stdout, r"RENDERER .+"); self.assertIn("RESULT ok", r.stdout)


class Drives(unittest.TestCase):
    def test_nvme(self):
        identify = bytearray(4096)
        identify[24:64] = b"Fast Drive 2TB".ljust(40)
        identify[64:72] = b"FW1.0".ljust(8)
        log = bytearray(512)
        log[1:3] = (273 + 41).to_bytes(2, "little"); log[3], log[5] = 100, 3
        log[160:176] = (2).to_bytes(16, "little"); log[128:144] = (1234).to_bytes(16, "little")
        d = smart.parse_nvme(bytes(identify), bytes(log))
        h = d["nvme_smart_health_information_log"]
        self.assertEqual((d["model_name"], d["smart_status"]["passed"]), ("Fast Drive 2TB", True))
        self.assertEqual((h["temperature"], h["percentage_used"], h["media_errors"], h["power_on_hours"]), (41, 3, 2, 1234))
        log[0] = 0x04                                                # critical warning: reliability degraded
        self.assertFalse(smart.parse_nvme(bytes(identify), bytes(log))["smart_status"]["passed"])

    def test_nvme_command_layout(self):
        self.assertEqual(struct.calcsize("<BBHIIIQQII6III"), 72)
        self.assertEqual(smart.NVME_ADMIN, (3 << 30) | (72 << 16) | (ord("N") << 8) | 0x41)

    def test_sata_status(self):
        desc = bytearray(22); desc[0] = 0x72; desc[7] = 14
        desc[8:10] = b"\x09\x0c"
        desc[8 + 9], desc[8 + 11] = 0x4F, 0xC2
        self.assertTrue(smart.status_from_sense(bytes(desc)))
        desc[8 + 9], desc[8 + 11] = 0xF4, 0x2C
        self.assertFalse(smart.status_from_sense(bytes(desc)))
        fixed = bytearray(18); fixed[0] = 0x70; fixed[10], fixed[11] = 0x4F, 0xC2
        self.assertTrue(smart.status_from_sense(bytes(fixed)))
        self.assertIsNone(smart.status_from_sense(b""))

    def test_sata_attributes_and_model(self):
        data = bytearray(512)
        for n, (aid, raw) in enumerate(((5, 8), (9, 4321), (194, 0x2A0F00000023), (197, 1))):
            data[2 + 12 * n] = aid
            data[2 + 12 * n + 5: 2 + 12 * n + 11] = raw.to_bytes(6, "little")
        a = smart.parse_attributes(bytes(data))
        self.assertEqual(a, {"reallocated_sectors": 8, "power_on_hours": 4321, "temperature": 0x23, "pending_sectors": 1})
        ident = bytearray(512)
        model = b"SSD 870 EVO 1TB".ljust(40)
        ident[54:94] = bytes(b for i in range(0, 40, 2) for b in (model[i + 1], model[i]))
        self.assertEqual(smart.ata_model(bytes(ident)), "SSD 870 EVO 1TB")

    def test_no_such_drive(self):
        self.assertIn("error", smart.health("sdzz9"))
        self.assertIn("error", smart.health("nvme9n9"))

    def test_struct_size(self):
        import ctypes
        self.assertEqual(ctypes.sizeof(smart.SgIoHdr), 88)           # the kernel's sg_io_hdr on x86_64


class Updates(unittest.TestCase):
    """checkupdates, built in: a local web server plays the mirror, small scripts play pacman-conf and pacman"""

    def setUp(self):
        import http.server, shutil, tempfile, threading
        from checkup import pacdb
        self.pacdb = pacdb
        self.t = tempfile.mkdtemp(prefix="cm-updates-")
        self.addCleanup(shutil.rmtree, self.t, True)
        os.makedirs(f"{self.t}/mirror/core"); os.makedirs(f"{self.t}/bin"); os.makedirs(f"{self.t}/var/local")
        with open(f"{self.t}/mirror/core/core.db", "wb") as f:
            f.write(b"list of core")
        handler = lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=f"{self.t}/mirror")
        http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        port = self.server.server_address[1]
        self.script("pacman-conf", f"""case "$*" in
  --repo-list) printf 'core\nextra\n' ;;
  "--repo=core Server") printf 'http://127.0.0.1:1/nothing-here\nhttp://127.0.0.1:{port}/core\n' ;;
  "--repo=extra Server") printf 'http://127.0.0.1:{port}/extra\n' ;;
  DBPath) echo {self.t}/var/ ;;
esac""")
        self.script("pacman", 'db=$3; [ -L $db/local ] && [ -s $db/sync/core.db ] || exit 3; echo "mesa 1-1 -> 2-1"; echo "held 1 -> 2 [ignored]"')
        self.old = os.environ.get("PATH"), pacdb.TMP
        os.environ["PATH"] = f"{self.t}/bin:{self.old[0]}"
        pacdb.TMP = __import__("pathlib").Path(self.t)

    def tearDown(self):
        os.environ["PATH"], self.pacdb.TMP = self.old

    def script(self, name, text):
        with open(f"{self.t}/bin/{name}", "w") as f:
            f.write("#!/bin/sh\n" + text + "\n")
        os.chmod(f"{self.t}/bin/{name}", 0o755)

    def test_a_repository_without_an_answer(self):
        rc, out, err = self.pacdb.checkupdates(timeout=5)
        self.assertEqual((rc, out), (1, "")); self.assertIn("extra", err)

    def test_updates(self):
        os.makedirs(f"{self.t}/mirror/extra")
        with open(f"{self.t}/mirror/extra/extra.db", "wb") as f:
            f.write(b"list of extra")
        rc, out, err = self.pacdb.checkupdates(timeout=5)
        self.assertEqual((rc, err), (0, ""), err)
        self.assertEqual(out, "mesa 1-1 -> 2-1\nheld 1 -> 2 [ignored]\n")
        db = f"{self.t}/computer-manager-db-{os.getuid()}"
        with open(f"{db}/sync/core.db", "rb") as f:
            self.assertEqual(f.read(), b"list of core")                            # from the second server: the first had nothing
        self.assertEqual(os.readlink(f"{db}/local"), f"{self.t}/var/local")         # pacman's own list of what's installed, only read
        self.assertEqual(self.pacdb.checkupdates(timeout=5)[0], 0)                 # again: only asked whether the lists changed


class Versions(unittest.TestCase):
    def test_like_pacman(self):
        from checkup.pacdb import vercmp
        for a, b, want in (("1.0", "1.0", 0), ("1.0", "1.1", -1), ("1.0.1", "1.0", 1), ("1.0a", "1.0", -1), ("1.0rc1", "1.0", -1),
                           ("1:1.0", "2.0", 1), ("1.0-1", "1.0-2", -1), ("1.0", "1.0-1", 0), ("6.18.2.arch1-1", "6.18.10.arch1-1", -1),
                           ("1.001", "1.1", 0), ("1.0+1", "1.0.1", 0), ("r1234.abc-1", "r1235.abc-1", -1), ("2.0-1", "1.99-10", 1),
                           ("1.5.a", "1.5", 1), ("1.5b", "1.5.1", -1), ("a", "1", -1)):
            self.assertEqual(vercmp(a, b), want, (a, b))
            self.assertEqual(vercmp(b, a), -want, (b, a))


class Words(unittest.TestCase):
    def test_english_comes_with_it(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("kd", os.path.join(APP, "legion", "key-debounce"))
        kd = importlib.util.module_from_spec(importlib.util.spec_from_loader("kd", loader)); loader.exec_module(kd)
        w = kd.Words([kd.LETTERS["b"]], folder="/no/hunspell/here")       # no hunspell dictionaries at all
        self.assertEqual(list(w.tables), ["en"])
        self.assertTrue(os.path.exists(os.path.join(APP, "legion", "words", "COPYING")))     # SCOWL's notice travels with it


class PipeWireJson(unittest.TestCase):
    """pw-json answers legion-session's questions the way its jq filters did"""
    SOURCES = [{"index": 40, "name": "alsa_output.pci.monitor"}, {"index": 41, "name": "mic", "active_port": "analog-input-mic"},
               {"index": 42, "name": "other", "active_port": None}]
    OUTS = [{"index": 1, "source": 40, "properties": {"application.name": "OBS"}},                                  # desktop sound: never
            {"index": 2, "source": 41, "properties": {"application.name": "Firefox"}},                              # follows the default
            {"index": 3, "source": 41, "properties": {"application.name": "OBS", "target.object": "mic"}},          # pointed at it
            {"index": 4, "source": 41, "properties": {"application.name": "Discord", "target.object": "mic"}},      # a voice app
            {"index": 5, "source": 41, "properties": {"node.name": "capture.mic_ns"}},                               # the noise filter
            {"index": 6, "source": 41, "properties": {"application.name": "x", "target.object": None, "node.target": "mic"}}]

    def q(self, data, *args):
        r = subprocess.run([os.path.join(APP, "legion", "pw-json"), *args], input=__import__("json").dumps(data), capture_output=True, text=True)
        return r.returncode, r.stdout.split()

    def test_queries(self):
        re = "WEBRTC VoiceEngine|[Dd]iscord|[Zz]oom"
        self.assertEqual(self.q(self.SOURCES, "monitors"), (0, ["[40]"]))
        self.assertEqual(self.q(self.OUTS, "mic-movers", "[40]", re), (0, ["2", "4"]))
        self.assertEqual(self.q(self.OUTS, "out-movers", re), (0, ["1", "2", "4", "5"]))
        self.assertEqual(self.q(self.OUTS, "builtin-users", "41", re), (0, ["3", "6"]))
        self.assertEqual(self.q(self.OUTS, "call-streams", re), (0, ["4"]))
        self.assertEqual(self.q(self.OUTS, "app-name", "3"), (0, ["OBS"]))
        self.assertEqual(self.q(self.OUTS, "app-name", "5"), (0, []))       # an empty line, as jq's // "" gave
        self.assertEqual(self.q([{"name": "bluez_card.1", "active_profile": "a2dp-sink"}], "card-profile", "bluez_card.1"), (0, ["a2dp-sink"]))
        self.assertEqual(self.q(self.SOURCES, "jack-headset", "mic")[0], 0)
        self.assertEqual(self.q(self.SOURCES, "jack-headset", "other")[0], 1)
        self.assertEqual(self.q(self.SOURCES, "jack-headset", "missing")[0], 4)
        self.assertEqual(self.q("not a list", "monitors")[0], 2)


class Notices(unittest.TestCase):
    """notify-send and kdialog, built in: a stand-in gdbus plays KDE's notification service"""

    def setUp(self):
        import tempfile, shutil
        self.t = tempfile.mkdtemp(prefix="cm-notes-")
        self.addCleanup(shutil.rmtree, self.t, True)
        self.old = os.environ["PATH"]
        os.environ["PATH"] = f"{self.t}:{self.old}"
        self.addCleanup(os.environ.__setitem__, "PATH", self.old)

    def gdbus(self, answer):
        with open(f"{self.t}/gdbus", "w") as f:
            f.write(f"""#!/bin/sh
if [ "$1" = monitor ]; then sleep 1; echo "/org/freedesktop/Notifications: org.freedesktop.Notifications.NotificationClosed (uint32 3, uint32 2)"
  echo "/org/freedesktop/Notifications: {answer}"; exec sleep 30; fi
printf '%s\\n' "$@" > {self.t}/call; echo "(uint32 7,)"
""")
        os.chmod(f"{self.t}/gdbus", 0o755)

    def test_notify(self):
        import desk
        self.gdbus("")
        self.assertEqual(desk.notify("Steam", "steam", "Steam GPU", "It's on the RTX", ms=5000), 7)
        with open(f"{self.t}/call") as f:
            args = f.read().splitlines()
        self.assertEqual(args[-8:], ["'Steam'", "uint32 0", "'steam'", "'Steam GPU'", "'It\\'s on the RTX'", "@as []", "{'urgency': <byte 1>}", "int32 5000"])

    def test_ask(self):
        import desk
        for signal, want in (("org.freedesktop.Notifications.ActionInvoked (uint32 7, 'yes')", 0),
                             ("org.freedesktop.Notifications.ActionInvoked (uint32 7, 'no')", 1),
                             ("org.freedesktop.Notifications.ActionInvoked (uint32 7, 'cancel')", 2),
                             ("org.freedesktop.Notifications.NotificationClosed (uint32 7, uint32 2)", 2),
                             ("org.freedesktop.Notifications.NotificationClosed (uint32 7, uint32 1)", 1)):
            self.gdbus(signal)
            self.assertEqual(desk.ask("Weekly update", "icon", "Weekly update", "Time?", "Update now", "Later", "Skip"), want, signal)
        with open(f"{self.t}/call") as f:
            self.assertIn("['yes', 'Update now', 'no', 'Later', 'cancel', 'Skip']", f.read())   # the other notification (3) didn't count


@unittest.skipUnless(os.access(STRESS, os.X_OK), "run make build first")
class AdministratorHelper(unittest.TestCase):
    def test_memory_and_drives(self):
        """checkup-root's part of the stability test, end to end: the memory test, then every drive's health"""
        r = subprocess.run([sys.executable, os.path.join(APP, "checkup-root"), "serve"], capture_output=True, text=True, timeout=120,
                           input='{"action": "stability", "args": ["--ram", 8, "--smart", 1, "--since", 0]}\n',
                           env=dict(os.environ, SUDO_UID=str(os.getuid())))
        self.assertIn("RAM_RC 0", r.stdout, r.stdout + r.stderr)
        self.assertIn("STAGE disks", r.stdout); self.assertIn("DONE", r.stdout)
        self.assertNotIn("Helper error", r.stdout)
        for line in r.stdout.splitlines():
            if line.startswith("SMART "):
                self.assertIn("data", __import__("json").loads(line[6:]))


if __name__ == "__main__":
    unittest.main()
