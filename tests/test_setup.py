"""What was Checkup until 1.0.0: the engine behind My setup, Stability test and Guide, run for real over its socket with a
pretend home folder; and the move from Laptop Control and Checkup, with the package's own script. No root needed."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = f"{ROOT}/app"


def put(path, text="", mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def get(path):
    with open(path) as f:
        return f.read()


class Home(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="cm-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.t, True)
        self.home, self.bin = f"{self.t}/home", f"{self.t}/bin"
        os.makedirs(self.home); os.makedirs(self.bin)
        os.makedirs(f"{self.t}/run", mode=0o700)
        self.env = dict(os.environ, HOME=self.home, COMPUTER_MANAGER_HOME=self.home, COMPUTER_MANAGER_LIB=APP, XDG_RUNTIME_DIR=f"{self.t}/run", PATH=f"{self.bin}:{os.environ['PATH']}",
                        COMPUTER_MANAGER_SYS=f"{self.t}/sys", PYTHONDONTWRITEBYTECODE="1")

    def cli(self, *a):
        r = subprocess.run([sys.executable, f"{APP}/computerctl", *a], capture_output=True, text=True, env=self.env, timeout=60)
        return r

    def fake(self, name, text):
        put(f"{self.bin}/{name}", "#!/bin/sh\n" + text, 0o755)


class Engine(Home):
    def setUp(self):
        super().setUp()
        repo = f"{self.home}/.local/src/laptop-control"          # the clone still has its old name
        for d in ("guides", "steps"):
            shutil.copytree(f"{ROOT}/{d}", f"{repo}/{d}")
        self.repo = repo
        put(f"{repo}/machines.json", json.dumps({"test-pc": {"label": "Test PC", "guide": "guides/test.md", "cpu": ["no such processor"], "checks": [], "steps": "steps/test", "limits": {}}}))
        put(f"{repo}/guides/test.md", "# Test PC\n\nHello [there](#sound), [`there`](#sound).\n\n<a id=\"snd\"></a>\n## Sound\n\n```bash\n# not a heading\n```\n\n---\n\n## Fix log\n\n<!-- checkup:fix-log -->\n")
        put(f"{repo}/steps/test/_lib.sh", "")
        put(f"{repo}/steps/test/010-hello.sh", '# title: Hello file\n# default: on\n# after: Wave.\ncheck() {\n  [ -e $HOME/hello ] || { echo "no hello yet"; return 1; }\n}\n\napply() {\necho making it\ntouch $HOME/hello\n}\n')
        put(f"{repo}/steps/test/020-extra.sh", '# title: Extra\n# default: off\ncheck() {\n  false\n}\n\napply() {\nfalse\ntouch $HOME/never\n}\n')
        put(f"{repo}/.git/HEAD", "ref: refs/heads/main\n")
        for tool in ("pkexec", "checkupdates", "systemctl", "flatpak", "nvidia-smi", "sbctl"):
            self.fake(tool, "exit 1")
        self.addCleanup(self.ask, "quit")

    def ask(self, what, **more):
        r = self.cli("engine", json.dumps({"ask": what, **more}))
        return json.loads(r.stdout or json.dumps({"error": r.stderr}))

    def wait(self, seconds=40):
        end = time.time() + seconds
        while time.time() < end:
            s = self.ask("state")
            if not s["job"]["running"]:
                return s
            time.sleep(0.2)
        self.fail("still running: " + str(s["job"]))

    def test_check_plan_apply(self):
        self.assertEqual(self.ask("state")["machine"]["id"], "unknown")
        self.assertEqual(self.ask("profiles")["profiles"], [{"id": "test-pc", "label": "Test PC"}])
        self.assertFalse(self.ask("machine", id="nonsense")["ok"])
        self.assertTrue(self.ask("machine", id="test-pc")["ok"])
        self.assertTrue(self.ask("check")["ok"])
        s = self.wait()
        rows = {r["id"]: r for r in s["results"]}
        self.assertEqual((rows["step:hello"]["status"], rows["step:hello"]["detail"]), ("fail", "No hello yet"))
        self.assertTrue(rows["step:extra"]["optional"])
        self.assertNotIn("results", self.ask("state", rev=s["rev"]))
        plan = self.ask("plan", ids=["step:hello"])["plan"]
        self.assertEqual((plan["commands"], plan["password"], plan["after"]), (["echo making it", f"touch {self.home}/hello"], False, ["Wave."]))
        self.assertFalse(os.path.exists(f"{self.home}/hello"))                       # showing it does nothing
        self.assertFalse(self.ask("apply", number=plan["number"] + 1)["ok"])
        self.assertTrue(self.ask("apply", number=plan["number"])["ok"])
        s = self.wait()
        self.assertTrue(os.path.exists(f"{self.home}/hello"))
        self.assertEqual((s["job"]["rc"], s["job"]["line"]), (0, "Afterwards:\n• Wave."))            # one to a line
        self.assertIn("making it", s["log"])
        self.assertEqual({r["id"]: r for r in s["results"]}["step:hello"]["status"], "ok")
        self.assertIn("**Fix:** Hello file", get(f"{self.repo}/guides/test.md"))
        self.assertFalse(self.ask("apply", number=plan["number"])["ok"])              # a plan runs once
        self.assertFalse(self.ask("plan", ids=["step:hello"])["ok"])

    def test_a_failing_step_stops_only_itself(self):
        put(f"{self.repo}/steps/test/030-later.sh", "# title: Later one\n# after: Look at it.\ncheck() {\n  [ -e $HOME/later ]\n}\n\napply() {\ntouch $HOME/later\n}\n")
        put(f"{self.repo}/steps/test/020-extra.sh", get(f"{self.repo}/steps/test/020-extra.sh").replace("# default: off", "# default: off\n# after: Never said."))
        self.ask("machine", id="test-pc"); self.ask("check"); self.wait()
        self.ask("apply", number=self.ask("plan", ids=["step:extra", "step:later"])["plan"]["number"])
        s = self.wait()
        self.assertTrue(os.path.exists(f"{self.home}/later"))
        self.assertNotEqual(s["job"]["rc"], 0)
        self.assertFalse(os.path.exists(f"{self.home}/never"))
        self.assertTrue(any("carry on: Extra" in l for l in s["log"])); self.assertFalse(any("\x1e" in l for l in s["log"]))
        # the card names the one that failed, without its afterwards note
        self.assertEqual(s["job"]["line"], "Couldn't finish: Extra. Everything else was done. The output below says why.\nAfterwards:\n• Look at it.")

    def test_refused_password(self):
        put(f"{self.repo}/steps/test/010-hello.sh", "# title: Root thing\ncheck() {\n  false\n}\n\napply() {\nsudo touch /nope\n}\n")
        self.ask("machine", id="test-pc"); self.ask("check"); self.wait()
        plan = self.ask("plan", ids=["step:hello"])["plan"]
        self.assertTrue(plan["password"])
        self.ask("apply", number=plan["number"]); s = self.wait()
        self.assertNotEqual(s["job"]["rc"], 0); self.assertTrue(any("refused" in l for l in s["log"]), s["log"])

    def test_ignore_and_name(self):
        self.ask("machine", id="test-pc"); self.ask("check"); self.wait()
        self.ask("ignore", id="step:hello", on=True)
        row = {r["id"]: r for r in self.wait()["results"]}["step:hello"]
        self.assertEqual((row["status"], row["ignored"], row["fix"]), ("skip", True, None))
        self.assertTrue(self.ask("rename", name="Desk's \"PC\"")["ok"])
        self.assertEqual(self.ask("state")["machine"]["display"], "Desk's \"PC\"")
        self.assertEqual(json.loads(get(f"{self.repo}/machines.json"))["test-pc"]["name"], "Desk's \"PC\"")
        self.assertTrue(os.path.exists(f"{self.home}/.config/computer-manager/setup.json"))

    def test_scan_leaves_own_programs_out(self):
        """The AUR is a pretend one: it has yours-truly, not mousewright"""
        code = f"""
import io, json, sys; sys.path.insert(0, {APP!r})
from checkup import discover as d
from types import SimpleNamespace as N
d.install_baseline = lambda: {{"base"}}; d.removed_by_you = lambda: set(); d.read = lambda p: ""; d.groups_configured = lambda: set(); d.login_shell = lambda: "/bin/fish"; d.which = lambda c: None
out = {{"-Qqe": "base krita mousewright yours-truly", "-Qqm": "mousewright yours-truly", "-Qq": "base", "system": "own.service theirs.service hand.service", "user": "own.service"}}
d._lines = lambda c: out[c[1]].split() if c[0] == "pacman" else out["user" if "--user" in c else "system"].split()
d._owner = lambda u, user=False: {{"own.service": "mousewright", "theirs.service": "yours-truly", "hand.service": "(not from a package)"}}[u]
asked = []
def web(url, timeout=0):
    asked.append(url)
    if sys.argv[1] == "offline": raise OSError("no network")
    return io.BytesIO(json.dumps({{"results": [{{"Name": "yours-truly"}}]}}).encode())
d.urllib.request.urlopen = web
print(json.dumps([sorted(f.id for f in d.scan(N(checks=[]), {{}})), asked]))
"""
        def scan(how):
            return json.loads(subprocess.run([sys.executable, "-c", code, how], capture_output=True, text=True, env=self.env, check=True).stdout)
        found, asked = scan("online")
        self.assertEqual(found, ["aur:yours-truly", "packages:krita", "services:hand.service", "services:theirs.service"])
        self.assertEqual(len(asked), 1); self.assertIn("arg%5B%5D=mousewright&arg%5B%5D=yours-truly", asked[0])
        self.assertEqual(scan("offline")[0], ["packages:krita", "services:hand.service"])       # nothing guessed; found next time
        code = code.replace("removed_by_you = lambda: set()", "removed_by_you = lambda: {'gcc-libs', 'libobjc', 'libreoffice-fresh', 'gone'}").replace('{"base"}', '{"base", "gcc-libs", "libobjc", "libreoffice-fresh", "gone"}')
        self.assertEqual([i for i in scan("online")[0] if i.startswith("remove")], ["remove:gone", "remove:libreoffice-fresh"])   # no libraries

    def test_guide_sections(self):
        self.ask("machine", id="test-pc")
        g = self.ask("guide")
        self.assertEqual([s["title"] for s in g["sections"]], ["Test PC", "Sound", "Fix log"])
        self.assertEqual(g["sections"][1]["anchors"], ["snd", "sound"])
        self.assertIn("# not a heading", g["sections"][1]["text"])
        self.assertEqual(g["sections"][0]["text"].count('href="#sound"'), 2)
        self.assertTrue(g["shared"]); self.assertEqual(g["path"], f"{self.repo}/guides/test.md")

    def test_stability(self):
        self.fake("systemd-inhibit", "touch %s/awake; exec sleep 60" % self.t)
        self.assertFalse(self.ask("test", parts=[])["ok"])
        self.assertTrue(self.ask("test", quick=True, parts=["cpu"])["ok"])
        self.assertFalse(self.ask("check")["ok"])                                    # one job at a time
        time.sleep(2.5)
        s = self.ask("state")
        self.assertEqual((s["job"]["kind"], s["test"]["stage"]), ("test", "Testing the processor"))
        self.assertGreater(s["test"]["total"], 200); self.assertTrue(s["test"]["history"])
        self.assertTrue(self.ask("stop")["ok"])
        t = self.wait(20)["test"]
        self.assertEqual(t["stage"], "Stopped"); self.assertIn("Stopped early", t["words"])
        self.assertTrue(os.path.exists(t["report"])); self.assertTrue(os.path.exists(f"{self.t}/awake"))

    def test_nothing_to_install(self):
        # the tests are built in: with no stress-ng, glmark2, memtester or smartctl anywhere, nothing is missing
        self.assertEqual(self.ask("state")["test"]["missing"], [])
        self.assertFalse(self.ask("plan_tools")["ok"])

    def test_only_yours_and_only_questions(self):
        self.ask("state")
        self.assertEqual(os.stat(f"{self.t}/run/computer-manager-setup.sock").st_mode & 0o777, 0o700)
        self.assertFalse(self.ask("over")["ok"]); self.assertFalse(self.ask("state", nonsense=1)["ok"])
        self.assertNotEqual(self.cli("engine", "nonsense").returncode, 0)
        self.assertTrue(self.ask("quit")["ok"]); time.sleep(1.2)
        self.assertFalse(os.path.exists(f"{self.t}/run/computer-manager-setup.sock"))

    def test_the_old_command(self):
        r = self.cli("machine", "--set", "test-pc")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("Test PC", r.stdout)


SPLIT = """pkgbase = waywallen-display
	makedepends = cmake
	depends = vulkan-icd-loader

pkgname = waywallen-display
	depends = qt6-base>=6.5

pkgname = plasma-wallpaper-waywallen
	depends = libplasma
	depends = waywallen-display=0.4.10

pkgname = gnome-shell-extension-waywallen
	depends = gnome-shell
"""


class Plans(unittest.TestCase):
    def run_code(self, code, *args):
        r = subprocess.run([sys.executable, "-c", code, *args], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=APP, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_shared_commands_belong_to_every_fix_that_has_them(self):
        got = self.run_code("""
import json
from checkup import runner, order
m = runner._merge_pacman([("sudo pacman -S --needed a", "A"), ("systemctl --user restart pipewire", "A"), ("sudo pacman -S --needed b", "B"), ("x", "A"),
                          ("x", "B"), ("systemctl --user restart pipewire", "B"), ("only c", "C")])
ran = []
rc = order.run([("user", l, o, l) for l, o in m], lambda l: ran.append(l) or (7 if l == "x" else 0), lambda t: None)
print(json.dumps([m, ran, rc]))""")
        self.assertEqual(got[0], [["sudo pacman -S --needed a b", ["A", "B"]], ["x", ["A", "B"]], ["systemctl --user restart pipewire", ["B", "A"]], ["only c", ["C"]]])
        self.assertEqual(got[1:], [["sudo pacman -S --needed a b", "x", "only c"], 7])

    def test_aur_package_built_together_with_others(self):
        """The whole way with pretend programs: the right repository is cloned, and only what's wanted gets installed"""
        got = self.run_code("""
import json, os, sys, tempfile, importlib.util
from importlib.machinery import SourceFileLoader
l = SourceFileLoader("root", sys.argv[1] + "/checkup-root"); s = importlib.util.spec_from_loader("root", l); m = importlib.util.module_from_spec(s); l.exec_module(m)
home, pkg, found = tempfile.mkdtemp(), "plasma-wallpaper-waywallen", []
rpc = json.dumps({"results": [{"Name": pkg, "PackageBase": "waywallen-display"}]})
class User:
    def __init__(self, answer=(0, rpc)): self.home, self.env, self.answer = home, {}, answer
    def expand(self, p): return p
    def cmd(self, argv): return argv
    def run(self, shell):
        found.append(shell.split("clone ")[1].split("'")[1]); d = shell.split("'")[-2]; os.makedirs(d); open(d + "/PKGBUILD", "w").close(); return 0
    def capture(self, argv, cwd=None):
        if argv[0] == "curl": return (*self.answer, "")
        if "--printsrcinfo" in argv: return 0, sys.argv[2], ""
        files = [f"{cwd}/{n}-0.4.10-1-x86_64.pkg.tar.zst" for n in ("waywallen-display", pkg, "gnome-shell-extension-waywallen")]
        for f in files: open(f, "w").close()
        return 0, chr(10).join(files), ""
m.stream = lambda cmd, **k: found.append([os.path.basename(c) for c in cmd]) or 0
m.say = lambda t: None
rc = m.aur(User(), pkg)
bases = [m.aur_base(User(a), pkg) for a in ((22, ""), (0, "<html>"), (0, rpc.replace("waywallen-display", "../x")))]
print(json.dumps([rc, found, bases, m.requirements("pkgbase = one\\n\\tdepends = a\\n\\npkgname = one\\n", "one")]))""", APP, SPLIT)
        self.assertEqual(got[0], 0)
        self.assertEqual(got[1][0], "https://aur.archlinux.org/waywallen-display.git")
        self.assertEqual(got[1][1][4:], ["vulkan-icd-loader", "cmake", "libplasma", "qt6-base"])
        self.assertEqual(got[1][3][3:], ["waywallen-display-0.4.10-1-x86_64.pkg.tar.zst", "plasma-wallpaper-waywallen-0.4.10-1-x86_64.pkg.tar.zst"])
        self.assertEqual(got[2], ["plasma-wallpaper-waywallen"] * 3)
        self.assertEqual(got[3], [["a"], ["one"]])


class Steps(unittest.TestCase):
    def test_every_command_stands_on_its_own(self):
        """apply() runs one line at a time, each in a shell of its own: no if, loop or function over several lines, no return"""
        code = """
import json, pathlib, sys
from checkup import runner, steps
print(json.dumps([[str(p), k, v] for p in sorted(pathlib.Path(sys.argv[1]).glob("*/[0-9]*.sh")) for k, v in runner.steps(steps.parse(p).apply)]))"""
        r = subprocess.run([sys.executable, "-c", code, f"{ROOT}/steps"], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=APP))
        commands = json.loads(r.stdout)
        self.assertGreater(len(commands), 100)
        wrong = []
        for path, kind, line in commands:
            if kind in ("root", "user"):
                c = subprocess.run(["bash", "-n", "-c", line], capture_output=True, text=True)
                if c.returncode or "\\nreturn" in line or line.split()[0] in ("return", "local"):
                    wrong.append(f"{path}: {line}: {c.stderr.strip()}")
        self.assertEqual(wrong, [])


    def test_gearwright_comes_from_the_newest_place(self):
        with tempfile.TemporaryDirectory() as t:
            step = f"{ROOT}/steps/legion-i9/files/gearwright/install-gearwright"
            os.makedirs(f"{t}/Downloads"); os.makedirs(f"{t}/bin")
            def text(version, name="gearwright"):
                return f'#!/bin/sh\n[ "$1" = install ] && echo "installing {version}" || echo "{name} {version}"\n'
            def program(path, version, name="gearwright"):
                put(path, text(version, name), 0o755)
            def github(version, inside=None):
                """A pretend curl: the address that "latest" leads to, and the file"""
                put(f"{t}/file", text(inside or version))
                put(f"{t}/bin/curl", f"""#!/bin/sh
echo "$*" >> {t}/asked
[ -n "{version}" ] || exit 6
case "$*" in
  *url_effective*) printf 'https://github.com/mrichman45/gearwright/releases/tag/v{version}' ;;
  *) while [ "$1" != -o ]; do shift; done; cp {t}/file "$2" ;;
esac
""", 0o755)
            def run():
                r = subprocess.run(["bash", step], capture_output=True, text=True, env={"HOME": t, "PATH": f"{t}/bin:/usr/bin:/bin"})
                return r.returncode, (r.stdout.splitlines() or [""])[-1], r.stderr
            github("")                                            # no network
            self.assertEqual(run()[0], 1); self.assertIn("Check the network", run()[2])
            program(f"{t}/bin/gearwright", "0.10.0")
            self.assertEqual(run()[0], 1)                         # no Controllers tab in that one
            program(f"{t}/Downloads/gearwright.run", "0.9.0"); program(f"{t}/Downloads/gearwright (1).run", "0.11.0")
            os.chmod(f"{t}/Downloads/gearwright (1).run", 0o644)  # as a browser saves it
            self.assertEqual(run()[:2], (0, "installing 0.11.0"))
            program(f"{t}/bin/gearwright", "0.12.0")
            self.assertEqual(run()[:2], (0, "installing 0.12.0"))
            program(f"{t}/Downloads/mousewright.run", "0.18.1", "mousewright")   # the name from before
            self.assertEqual(run()[:2], (0, "installing 0.18.1"))
            github("0.19.0")
            self.assertEqual(run()[:2], (0, "installing 0.19.0"))
            self.assertIn("releases/download/v0.19.0/gearwright.run", get(f"{t}/asked"))
            github("0.20.0", inside="0.1.0")                      # not what it says it is
            self.assertEqual(run()[:2], (0, "installing 0.18.1"))
            os.remove(f"{t}/asked"); github("0.18.1")             # nothing newer there, so nothing is downloaded
            self.assertEqual(run()[:2], (0, "installing 0.18.1"))
            self.assertNotIn("/download/", get(f"{t}/asked"))

    def test_gearwright_keeps_its_controller_service(self):
        """/usr/local/lib/pad-control is Gearwright's own, not an old copy of Pad Control"""
        for p in pathlib.Path(f"{ROOT}/steps").glob("*/[0-9]*.sh"):
            body = p.read_text().partition("apply()")[2]
            self.assertNotRegex(body, r"rm .*/usr/local/(lib/pad-control|bin/pad)", p)


class Pull(Home):
    """The update against real git repositories: a pretend GitHub, and a clone where Computer Manager wrote in the guide"""
    GUIDE = "# PC\n\n## Sound\n\nOld words.\n\n---\n\n## Fix log\n\n<!-- checkup:fix-log -->\n\n### Day 1\n- old\n"

    def git(self, *a, at="w"):
        r = subprocess.run(["git", "-C", f"{self.t}/{at}", "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def setUp(self):
        super().setUp()
        self.env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", PYTHONPATH=APP)
        os.makedirs(f"{self.t}/a/guides"); os.makedirs(f"{self.t}/hub.git")
        self.git("init", "-q", "--bare", "-b", "main", at="hub.git"); self.git("init", "-q", "-b", "main", at="a")
        self.pcs = {"pc": {"label": "PC", "guide": "guides/pc.md", "extras": {"packages": ["a"]}}, "other": {"label": "Other", "extras": {"services": ["computer-manager.service"]}}}
        self.write("a", self.GUIDE, self.pcs); put(f"{self.t}/a/PKGBUILD", "pkgver=1\n"); put(f"{self.t}/a/run.sh", "one\n", 0o755)
        self.up("start"); subprocess.run(["git", "clone", "-q", f"{self.t}/hub.git", f"{self.t}/w"], env=self.env, check=True)

    def write(self, where, guide, pcs):
        put(f"{self.t}/{where}/guides/pc.md", guide); put(f"{self.t}/{where}/machines.json", json.dumps(pcs, indent=2) + "\n")

    def up(self, words):
        self.git("add", "-A", at="a"); self.git("commit", "-qm", words, at="a"); self.git("push", "-q", f"{self.t}/hub.git", "main", at="a")

    def pull(self):
        return subprocess.run([sys.executable, "-m", "checkup.pull", f"{self.t}/w"], capture_output=True, text=True, env=self.env)

    def both_changed(self):
        self.pcs["pc"]["extras"] = {"packages": ["a", "hub"]}
        self.write("a", self.GUIDE.replace("Old words", "New words").replace("### Day 1", "### Day 2, hub\n- hub\n\n### Day 1"), self.pcs)
        put(f"{self.t}/a/PKGBUILD", "pkgver=2\n"); self.up("newer")
        self.pcs["pc"].update(name="Mine", extras={"packages": ["a", "here"], "remove": ["gcc-libs"], "services": ["key-debounce.service"]})
        self.write("w", self.GUIDE.replace("### Day 1", "### Day 2, here\n- here\n\n### Day 1").replace("---\n\n## Fix", "---\n\n<!-- checkup:found:start -->\n## Also\n<!-- checkup:found:end -->\n\n---\n\n## Fix"), self.pcs)

    def check_both(self):
        g, pc = get(f"{self.t}/w/guides/pc.md"), json.loads(get(f"{self.t}/w/machines.json"))
        self.assertEqual([l for l in g.split("\n") if l.startswith("### ")], ["### Day 2, here", "### Day 2, hub", "### Day 1"])
        self.assertIn("New words", g); self.assertNotIn("Old words", g)
        self.assertEqual(g.count("sudo pacman -S --needed a hub here"), 1); self.assertNotIn("gcc-libs", g)
        self.assertEqual(pc["pc"]["extras"], {"packages": ["a", "hub", "here"]}); self.assertEqual(pc["pc"]["name"], "Mine")
        self.assertEqual(pc["other"]["extras"], {"services": ["computer-manager.service"]})          # somebody else's entry is left alone
        self.assertEqual(get(f"{self.t}/w/PKGBUILD"), "pkgver=2\n")

    def test_both_sides_wrote(self):
        self.both_changed()
        r = self.pull(); self.assertEqual(r.returncode, 0, r.stderr); self.check_both()
        self.assertIn("kept in: guides/pc.md, machines.json", r.stdout)
        once = get(f"{self.t}/w/guides/pc.md")
        self.assertEqual(self.pull().returncode, 0); self.assertEqual(get(f"{self.t}/w/guides/pc.md"), once)       # again changes nothing
        self.assertIn("Day 2, here", self.git("show", "refs/computer-manager/before-update:guides/pc.md"))

    def test_after_a_share_that_never_arrived(self):
        self.both_changed(); self.git("commit", "-qam", "not uploaded")
        self.assertEqual(self.pull().returncode, 0); self.check_both()
        self.assertEqual(self.git("rev-list", "--count", "origin/main..HEAD").strip(), "0")

    def test_already_shared_and_nothing_new(self):
        self.pull(); self.assertEqual(self.git("status", "--short"), "")
        put(f"{self.t}/w/makepkg-leftover", "x"); self.pull(); self.assertTrue(os.path.exists(f"{self.t}/w/makepkg-leftover"))

    def test_other_files(self):
        put(f"{self.t}/w/run.sh", "mine\n", 0o755); put(f"{self.t}/w/PKGBUILD", "pkgver=mine\n")
        put(f"{self.t}/a/PKGBUILD", "pkgver=2\n"); self.up("newer")
        r = self.pull()
        self.assertEqual((get(f"{self.t}/w/run.sh"), os.stat(f"{self.t}/w/run.sh").st_mode & 0o777), ("mine\n", 0o755))
        self.assertEqual(get(f"{self.t}/w/PKGBUILD"), "pkgver=2\n"); self.assertIn("PKGBUILD was changed here and on GitHub", r.stdout)
        self.assertEqual(self.git("show", "refs/computer-manager/before-update:PKGBUILD"), "pkgver=mine\n")

    def test_no_connection_changes_nothing(self):
        self.both_changed(); before = get(f"{self.t}/w/guides/pc.md")
        shutil.rmtree(f"{self.t}/hub.git"); r = self.pull()
        self.assertEqual((r.returncode, get(f"{self.t}/w/guides/pc.md")), (1, before)); self.assertIn("nothing was changed", r.stderr)

    def test_share(self):
        self.both_changed()
        lines = json.loads(subprocess.run([sys.executable, "-c", "import json, sys; from checkup import guide; print(json.dumps(guide.sync_script(sys.argv[1])))", f"{self.t}/w/guides/pc.md"],
                                          capture_output=True, text=True, env=self.env, check=True).stdout)
        for l in lines:
            r = subprocess.run(["bash", "-c", l], capture_output=True, text=True, env=self.env); self.assertEqual(r.returncode, 0, l + r.stdout + r.stderr)
        self.check_both(); self.assertEqual(self.git("status", "-sb").strip(), "## main...origin/main")
        self.assertIn("Day 2, here", self.git("show", "main:guides/pc.md", at="hub.git"))


class WebcamPage(unittest.TestCase):
    """kcm-webcam goes where Gearwright sets the webcam, and stays where it doesn't"""
    def look(self, version, page, name="gearwright"):
        from unittest import mock
        sys.path.insert(0, os.path.join(ROOT, "app"))
        from checkup import checks, health
        versions = {"kcm-webcam": page}
        said = lambda command, *a, **k: (0, f"{name} {version}\n", "") if version and command[0] == name else (127, "", "not found")
        ctx = mock.Mock(); ctx.expects.return_value = True
        with mock.patch.object(checks, "run", side_effect=said), mock.patch.object(checks, "pkg_version", versions.get), \
             mock.patch.object(health, "pkg_version", versions.get), mock.patch.object(checks, "unit_state", return_value=("enabled", "active")), \
             mock.patch.object(health, "unit_state", return_value=("enabled", "active")):
            return checks.c_webcam_page(ctx), checks.c_webcam_service(ctx), health.h_webcam_service(ctx)

    def test_removed_with_gearwright(self):
        page, service, running = self.look("0.15.0", "0.2.1-1")
        self.assertEqual(page.status, "warn")
        self.assertEqual(page.fix.script[-1], "sudo pacman -Rns kcm-webcam")
        self.assertEqual((service, running), (None, None))
        self.assertEqual(self.look("0.14.0", None), (None, None, None))
        self.assertEqual(self.look("0.18.1", None, "mousewright"), (None, None, None))   # its name before

    def test_kept_without_it(self):
        for old in (None, "0.13.0"):
            page, service, running = self.look(old, "0.2.1-1")
            self.assertEqual([r.status for r in (page, service, running)], ["ok"] * 3)
        self.assertEqual(self.look(None, None)[0].status, "fail")


class MicLevel(Home):
    """The MSI's mic step against a pretend pactl"""
    def go(self, volume, port):
        put(f"{self.t}/sources", "Source #1\n\tName: alsa_output.pci-0000_00_1f.3.analog-stereo.monitor\n\tVolume: front-left: 1 / 100% / 0 dB\n"
            "Source #2\n\tName: alsa_input.usb-X.analog-stereo\n\tVolume: front-left: 1 / 100% / 0 dB\n\tActive Port: analog-input-mic\n"
            f"Source #3\n\tName: alsa_input.pci-0000_00_1f.3.analog-stereo\n\tVolume: front-left: 1 / {volume}% / 0 dB,   front-right: 1 / {volume}% / 0 dB\n"
            f"\t        balance 0.00\n\tBase Volume: 6554 /  10% / -60.00 dB\n\tActive Port: {port}\n")
        put(f"{self.t}/ran", "")
        self.fake("pactl", f'[ "$1" = list ] && cat {self.t}/sources || echo "$@" >> {self.t}/ran')
        step = f"{ROOT}/steps/msi-gf75/018-mic-level.sh"
        ok = subprocess.run(["bash", "-c", f". {step}; check"], env=self.env, capture_output=True, text=True)
        line = next(l for l in get(step).splitlines() if "set-source-volume" in l)
        subprocess.run(["bash", "-c", line], env=self.env, check=True)
        return ok.returncode, ok.stdout.strip(), get(f"{self.t}/ran").strip()

    def test_level(self):
        set_it = "set-source-volume alsa_input.pci-0000_00_1f.3.analog-stereo 20%"
        self.assertEqual(self.go(100, "analog-input-internal-mic"), (1, "the built-in mic is at 100%, which gives static", set_it))
        self.assertEqual(self.go(22, "analog-input-internal-mic")[0], 0)
        self.assertEqual(self.go(100, "analog-input-mic"), (0, "", ""))        # a headset in the jack: left alone


class SpeakerTuning(Home):
    """The MSI step's download line: a wrong file is never used, and a copy in Downloads is the way out"""
    def go(self, body, sha_ok):
        put(f"{self.home}/.local/bin/msi-speaker-ir", f'#!/bin/sh\necho "ir $1" >> {self.home}/ran\n', 0o755)
        self.fake("curl", f'while [ "$1" != -o ]; do shift; done; {body}')
        self.fake("sha256sum", f"cat >/dev/null; exit {0 if sha_ok else 1}")
        line = next(l for l in get(f"{ROOT}/steps/msi-gf75/017-speaker-tuning.sh").splitlines() if "download.msi.com" in l)
        subprocess.run(["bash", "-c", line], env=dict(self.env, R=self.t), capture_output=True)
        ran = get(f"{self.home}/ran").split("\n")[:-1]
        os.remove(f"{self.home}/ran")
        return ran

    def test_download(self):
        self.assertEqual(self.go('echo x > "$2"', True), [f"ir {self.t}/nahimic.zip"])
        self.assertEqual(self.go('echo x > "$2"', False), ["ir "])
        self.assertEqual(self.go("exit 22", True), ["ir "])


class Guides(unittest.TestCase):
    def test_every_computer(self):
        sys.path.insert(0, APP)
        from checkup import engine, steps
        for mid, p in json.loads(get(f"{ROOT}/machines.json")).items():
            if mid.startswith("_"):
                continue
            self.assertGreater(len(engine.sections(f"{ROOT}/{p['guide']}")), 3, mid)
            folder = f"{ROOT}/{p.get('steps', '')}"
            for f in os.listdir(folder) if p.get("steps") else []:
                if f.endswith(".sh"):
                    self.assertEqual(subprocess.run(["bash", "-n", f"{folder}/{f}"]).returncode, 0, f)
                    if f[0].isdigit():
                        self.assertTrue(steps.parse(pathlib.Path(f"{folder}/{f}")).title, f)


class Moved(Home):
    def test_settings_come_along(self):
        h = self.home
        put(f"{h}/.config/laptop-control/session.json", '{"keyboard_light": true}'); put(f"{h}/.config/laptop-control/keyboard.toml", "looks")
        put(f"{h}/.config/computer-manager/keyboard.toml", "newer")
        put(f"{h}/.local/state/laptop-control/light-transferred"); put(f"{h}/.config/checkup/config.json", '{"machine": "hp-17", "ignored": ["dns"]}')
        put(f"{h}/.local/state/checkup/state.json", "{}")
        os.makedirs(f"{h}/.local/bin"); os.symlink("/usr/lib/laptop-control/legion/gpu-run", f"{h}/.local/bin/gpu-run"); os.symlink("/usr/bin/true", f"{h}/.local/bin/mine")
        self.cli("version")
        self.assertEqual(json.loads(get(f"{h}/.config/computer-manager/session.json")), {"keyboard_light": True})
        self.assertEqual(get(f"{h}/.config/computer-manager/keyboard.toml"), "newer")
        self.assertTrue(os.path.exists(f"{h}/.local/state/computer-manager/light-transferred")); self.assertFalse(os.path.exists(f"{h}/.config/checkup"))
        self.assertEqual(os.readlink(f"{h}/.local/bin/gpu-run"), f"{APP}/legion/gpu-run"); self.assertEqual(os.readlink(f"{h}/.local/bin/mine"), "/usr/bin/true")
        r = self.cli("machine")
        self.assertIn("hp-17", r.stdout, r.stderr)

    def package(self, func, stopped=()):
        """Runs the package's script on a pretend system"""
        text = get(f"{ROOT}/computer-manager.install")
        for d in ("/var/lib", "/etc/", "/run/", "/usr/lib/"):
            text = text.replace(f" {d}", f" {self.t}{d}")
        text = text.replace("/dev/null", "@null@").replace("@null@", "/dev/null")
        self.fake("systemctl", f'echo "$@" >> {self.t}/calls')
        self.fake("udevadm", "exit 0")
        self.fake("journalctl", 'case "$*" in ' + "".join(f"*UNIT={u}*) echo Stopped;; " for u in stopped) + " esac")
        r = subprocess.run(["bash", "-c", f"set -u\n{text}\n{func}"], capture_output=True, text=True, env=self.env)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout, get(f"{self.t}/calls") if os.path.exists(f"{self.t}/calls") else ""

    def test_package_takes_over(self):
        put(f"{self.t}/var/lib/laptop-control/tuning.json", "mine"); put(f"{self.t}/var/lib/laptop-control/debounce.json", "[]")
        put(f"{self.t}/etc/laptop-control/automation.conf", "x=1"); put(f"{self.t}/run/laptop-control/tuning-before", "lenovo")
        wants = f"{self.t}/etc/systemd/system/multi-user.target.wants"
        os.makedirs(wants); os.symlink("/usr/lib/systemd/system/laptop-control-macros.service", f"{wants}/laptop-control-macros.service")
        out, calls = self.package("post_install", ["laptop-control-debounce.service"])
        self.assertEqual((get(f"{self.t}/var/lib/computer-manager/tuning.json"), get(f"{self.t}/etc/computer-manager/automation.conf"), get(f"{self.t}/run/computer-manager/tuning-before")), ("mine", "x=1", "lenovo"))
        self.assertEqual(os.listdir(wants), []); self.assertFalse(os.path.exists(f"{self.t}/var/lib/laptop-control"))
        for unit in ("", "-macros", "-debounce"):
            self.assertIn(f"enable --now computer-manager{unit}.service", calls)
        self.assertLess(calls.index("stop laptop-control.service"), calls.index("enable --now computer-manager.service"))

    def test_package_leaves_a_filter_that_was_off(self):
        put(f"{self.t}/var/lib/laptop-control/debounce.json", "[]")
        out, calls = self.package("post_install")
        self.assertNotIn("enable --now computer-manager-debounce", calls); self.assertNotIn("enable --now computer-manager-macros", calls)
        self.assertIn("keyboard filter is off", out)

    def test_package_first_install(self):
        out, calls = self.package("post_install")
        self.assertIn("systemctl enable --now computer-manager.service", out); self.assertEqual(calls, "")

    def test_what_gets_installed(self):
        subprocess.run(["make", "-s", "-C", ROOT, "install", f"DESTDIR={self.t}/pkg"], check=True, capture_output=True)
        root = f"{self.t}/pkg/usr"
        for link, to in (("laptopctl", "computerctl"), ("checkup", "computer-manager"), ("laptop-control", "computer-manager")):
            self.assertEqual(os.readlink(f"{root}/bin/{link}"), to)
        for f in ("lib/computer-manager/checkup/engine.py", "lib/computer-manager/checkup-root", "lib/computer-manager/moved.py", "share/computer-manager/steps/hp-17/_lib.sh", "share/computer-manager/guides/legion-i9.md",
                  "share/polkit-1/actions/org.computermanager.setup.policy", "share/plasma/plasmoids/org.laptopcontrol.widget/metadata.json"):
            self.assertTrue(os.path.exists(f"{root}/{f}"), f)
        self.assertTrue(os.access(f"{root}/lib/computer-manager/cm-stress", os.X_OK))     # the built-in stability tests
        for d, _, fs in os.walk(f"{root}/lib"):                    # nothing still points at the old folders
            for f in fs:
                if f not in ("moved.py", "session.py", "discover.py", "cm-stress") and not f.endswith(".pyc"):
                    self.assertNotIn("/laptop-control", get(f"{d}/{f}").replace(".local/src/laptop-control", "").replace("(computer-manager|laptop-control)", ""), f)
        env = dict(self.env); env.pop("COMPUTER_MANAGER_LIB")
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, '{root}/lib/computer-manager'); from checkup import util, steps, engine; print(util.helper_path())"], capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), f"{root}/lib/computer-manager/checkup-root", r.stderr)


if __name__ == "__main__":
    unittest.main()
