"""Load the Computer Manager app and widget offscreen with stub org.kde modules and a fake service status, visit every
page, and fail on any QML warning. Screenshots go to tests/qml/shots/. Needs PySide6 (not on the target machine:
this is a development check). Run: python3 tests/qml/render.py"""
import json, os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QObject, Slot, QUrl, QTimer, QCoreApplication
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType, qmlRegisterSingletonType, QmlElement, QmlAttached, QmlUncreatable, QmlAnonymous
from PySide6.QtQuick import QQuickWindow, QQuickView
from PySide6.QtCore import Property, Signal, QPointF, Qt, QMetaObject, Q_ARG
from PySide6.QtTest import QTest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
STUBS = os.path.join(HERE, "stubs")
SHOTS = os.path.join(HERE, "shots")

QML_IMPORT_NAME = "org.kde.kirigami"
QML_IMPORT_MAJOR_VERSION = 2


@QmlAnonymous
class FormDataAttached(QObject):
    changed = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self._label, self._section, self._buddy = "", False, None
    def gl(self): return self._label
    def sl(self, v): self._label = v; self.changed.emit()
    label = Property(str, gl, sl, notify=changed)
    def gs(self): return self._section
    def ss(self, v): self._section = v; self.changed.emit()
    isSection = Property(bool, gs, ss, notify=changed)
    def gb(self): return self._buddy
    def sb(self, v): self._buddy = v; self.changed.emit()
    buddyFor = Property(QObject, gb, sb, notify=changed)


@QmlElement
@QmlUncreatable("only attached")
@QmlAttached(FormDataAttached)
class FormData(QObject):
    @staticmethod
    def qmlAttachedProperties(self, o):
        return FormDataAttached(o)


@QmlAnonymous
class PlasmoidAttachedObj(QObject):
    changed = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self._icon, self._status = "", 0
    def gi(self): return self._icon
    def si(self, v): self._icon = v; self.changed.emit()
    icon = Property(str, gi, si, notify=changed)
    def gs(self): return self._status
    def ss(self, v): self._status = v; self.changed.emit()
    status = Property(int, gs, ss, notify=changed)


QML_IMPORT_NAME = "org.kde.plasma.plasmoid"


@QmlElement
@QmlUncreatable("only attached")
@QmlAttached(PlasmoidAttachedObj)
class Plasmoid(QObject):
    @staticmethod
    def qmlAttachedProperties(self, o):
        return PlasmoidAttachedObj(o)


def stub(name):
    return QUrl.fromLocalFile(os.path.join(STUBS, name + ".qml"))


for t in ("ApplicationWindow", "Page", "FormLayout", "Heading", "Icon", "Separator", "InlineMessage", "Action"):
    qmlRegisterType(stub(t), "org.kde.kirigami", 2, 0, t)
qmlRegisterType(stub("MessageType"), "org.kde.kirigami", 2, 0, "MessageType")
for t in ("Units", "Theme"):
    qmlRegisterSingletonType(stub(t), "org.kde.kirigami", 2, 0, t)
qmlRegisterType(stub("DataSource"), "org.kde.plasma.plasma5support", 2, 0, "DataSource")
qmlRegisterType(stub("PlasmoidItem"), "org.kde.plasma.plasmoid", 2, 0, "PlasmoidItem")
qmlRegisterType(stub("Types"), "org.kde.plasma.core", 2, 0, "Types")
# PlasmaComponents: the plain Qt Quick Controls stand in
for t in ("Label", "Button", "ToolButton", "ProgressBar", "ItemDelegate"):
    qmlRegisterType(QUrl.fromLocalFile(os.path.join(STUBS, "pc_" + t + ".qml")), "org.kde.plasma.components", 3, 0, t)

STATUS = {
    "service": "running", "version": "0.9.0", "vantage": False,
    "laptop": {"name": "Legion Pro 7 16IRX8H", "type": "82WQ", "bios": "KWCN54WW", "legion": True, "kind": "laptop"},
    "driver": {"legion": True, "ideapad": True}, "mode": "balanced", "modes": ["quiet", "balanced", "performance", "custom"],
    "switches": dict({k: {"available": True, "on": k in ("charge_limit", "overdrive", "touchpad")} for k in (
        "charge_limit", "rapid_charge", "overdrive", "fn_lock", "win_lock", "touchpad", "usb_charging")},
        fan_full={"available": True, "on": False, "returns_to": None}),
    "graphics": {"available": True, "mode": "hybrid", "pending": None}, "rtx": "suspended",
    "sensors": {"cpu_temp": 51, "gpu_temp": None, "fans": [{"name": "Fan 1", "rpm": 1900}, {"name": "Fan 2", "rpm": 2000}]},
    "battery": {"percent": 79, "state": "Not charging", "charger": True, "watts": 0, "health": 91},
}
STATUS["switches"].update(camera={"available": True, "on": True}, rtx_audio={"available": True, "on": False},
                          keyboard_filter={"available": True, "on": True, "ms": 45}, lenovo_keys={"available": True, "on": True},
                          legion_power={"available": True, "on": True}, legion_session={"available": True, "on": True})
LOOK = {"color": "#00aaff", "color2": "#6a00ff", "speed": 1.0, "brightness": 1.0, "reactive": "glow", "reactive_color": "#ffffff", "fade": 0.6}
STATUS["switches"]["keyboard_light"] = {"available": True, "on": True}
STATUS["light"] = {"current": "sunset", "error": "", "now": {"instead": "", "game": None, "error": ""}, "looks": [
    dict(LOOK, key=k, label=n, own=k == "sunset", effect=e) for k, n, e in (
        ("auto", "Default", "wave"), ("rainbow", "Rainbow", "rainbow"), ("sunset", "Sunset", "breathing"),
        ("battery", "On battery", "static"), ("game", "While a game runs", "static"))]}
STATUS["light"]["looks"][2]["keys"] = {"6d": "#ff0000", "43": "#ff0000", "6e": "#ff0000", "58": "#ff0000", "f5": "#00ff00"}
for l in STATUS["light"]["looks"]:
    l.setdefault("keys", {})
STATUS["switches"]["auto_close"] = {"available": True, "on": True}
STATUS.update(cpu={"cores": [900 + (i * 613) % 4400 for i in range(32)], "throttle": 12, "ghz": 1.53, "max_ghz": 5.4, "busy": 100, "total": 1000}, memory={"used": 9.6e9, "total": 33.2e9},
              drives=[{"where": "/run/media/me/Games", "disk": "nvme1n1", "model": "Samsung SSD 980 PRO 2TB", "used": 1.42e12, "total": 2.0e12},
                      {"where": "/", "disk": "nvme0n1", "model": "SAMSUNG MZVL21T0HCLR", "used": 0.93e12, "total": 1.0e12}],
              battery_details={"percent": 59.0, "now": 52.47, "full": 88.92, "design": 99.9, "cycles": 286, "chemistry": "Li-ion", "temp": 20, "watts": 31.2, "minutes": 102, "state": "Discharging"},
              macros={"when": "always", "running": True, "keys": {"7": {"events": [[29, 1, 0], [46, 1, 90], [46, 0, 60], [29, 0, 40]], "repeat": 2, "waits": True}}})
BUSY = dict(STATUS, mode="custom", vantage=True, rtx="active", graphics={"available": True, "mode": "hybrid", "pending": "discrete"},
            sensors={"cpu_temp": 88, "gpu_temp": 74, "fans": [{"name": "Fan 1", "rpm": 7000}, {"name": "Fan 2", "rpm": 7100}]},
            switches=dict(STATUS["switches"], overdrive={"available": False, "on": None},
                          fan_full={"available": True, "on": True, "returns_to": "performance"}))
V14 = dict(STATUS, laptop={"name": "Lenovo V14 G5 IRL", "type": "83HD", "bios": "", "legion": False}, rtx=None,
           driver={"legion": False, "ideapad": True}, modes=["quiet", "balanced", "performance"],
           graphics={"available": False, "mode": None, "pending": None}, sensors={"cpu_temp": 47, "gpu_temp": None, "fans": []},
           switches={k: dict(v, available=k in ("charge_limit", "fn_lock", "usb_charging")) for k, v in STATUS["switches"].items()})
del V14["light"], V14["macros"]
TRACE = [[60 + i, 60, i] for i in range(40)] + [[100 - i * 0.45, 28.4, 40 + i] for i in range(60)]
CAL = {"running": False, "auto": True, "steps": ["charge", "unplug", "drain", "plug", "recharge"], "last": {"when": 1798000000, "before": 90, "after": 89}}
STATUS["calibration"] = CAL
BATTERY = dict(STATUS, calibration=dict(CAL, running=True, trace=TRACE, every=60, step="drain", title="Running down to 6%", text="At 73%, about 2 h 35 min to go. This happens by itself, so the fans may be louder; you can use the laptop meanwhile. Keep the lid open, and save your work now and then. You'll get a notice when it's time to plug it in.", started=1798000000), blocked={"performance": "Performance needs the charger."}, battery={"percent": 73, "state": "Discharging", "charger": False, "watts": 14, "health": 89})
V14["switches"]["auto_close"] = {"available": True, "on": False}
V14["switches"]["power_limits"] = {"available": True, "on": True, "watts": 18, "range": [16, 18], "problem": ""}
V14_PROBLEM = dict(V14, mode="performance", switches=dict(V14["switches"], power_limits={"available": True, "on": False, "watts": 18, "range": None, "problem": "not a data vault"}))
off = {k: {"available": False, "on": None} for k in STATUS["switches"]}
# another Legion than the 16IRX8H: no power automation, Tuning, lights or macros
NINE = dict(STATUS, laptop={"name": "Legion 9 18IAX10", "type": "83EY", "bios": "RZCN32WW", "legion": True, "tuned": False, "kind": "laptop"}, modes=["quiet", "balanced", "performance"],
            graphics={"available": False, "mode": None, "pending": None}, macros=None,
            switches=dict(STATUS["switches"], **{k: {"available": False, "on": None} for k in ("legion_power", "keyboard_light")}, fan_full={"available": False, "on": None, "returns_to": None}))
del NINE["light"]
MSI = dict(V14, laptop={"name": "MSI GF75 Thin 10SCXR", "type": "MS-17F4", "bios": "E17F4IMS.10F", "legion": False}, msi=True, rtx="suspended", mode="turbo",
           driver={"legion": False, "ideapad": False, "msi": True}, modes=["quiet", "balanced", "performance", "turbo"],
           kbd_backlight={"available": True, "level": 2, "max": 3},
           sensors={"cpu_temp": 58, "gpu_temp": None, "fans": [{"name": "CPU fan", "rpm": 3100}, {"name": "GPU fan", "rpm": 0}]},
           switches=dict(off, power_limits={"available": False, "on": None}, charge_limit={"available": True, "on": True, "level": 60},
                         camera={"available": True, "on": True}, fan_full={"available": True, "on": False, "returns_to": None},
                         fn_left={"available": True, "on": True}, speaker_tuning={"available": True, "on": True}))
MSI_NO_DRIVER = dict(MSI, driver={"legion": False, "ideapad": False, "msi": False}, mode=None, modes=[], kbd_backlight={"available": False, "level": None, "max": 0},
                     switches=off, sensors={"cpu_temp": 58, "gpu_temp": None, "fans": []})
sys.path.insert(0, os.path.join(ROOT, "app"))
os.environ["COMPUTER_MANAGER_ROOT"] = os.environ["COMPUTER_MANAGER_HOME"] = "/nonexistent"
os.environ["COMPUTER_MANAGER_LIB"] = os.path.join(ROOT, "app")
import automation
TUNING = {"ok": True, "available": True, "custom": True, "rtx_awake": False, "cpu_watts": 120, "full": {"gpu_base": 150, "gpu_boost": 25},
          "settings": {"on": True, "values": {"cpu_long": 140, "gpu_boost": 25}, "curve": [1, 1, 2, 3, 4, 6, 7, 8, 10, 10], "clocks": {"core": 120, "mem": 500}, "clocks_on": True, "stopped": False},
          "limits": {k: {"low": lo, "high": hi, "unit": u, "now": n, "normal": n, "problem": p, "waits": n is None} for k, lo, hi, u, n, p in (
              ("cpu_long", 35, 157, "W", 120, "the laptop made it 120 W"), ("cpu_short", 35, 200, "W", 162, ""), ("cpu_both", 35, 157, "W", 55, ""), ("cpu_tau", 1, 56, "s", 28, ""),
              ("cpu_temp", 75, 100, "°C", 100, ""), ("gpu_base", 60, 150, "W", None, ""), ("gpu_boost", 0, 25, "W", None, ""), ("gpu_temp", 70, 87, "°C", None, ""))},
          "curve": {"available": True, "now": [1, 1, 2, 3, 4, 6, 7, 8, 10, 10], "normal": list(range(1, 11)), "low": [1, 1, 1, 1, 1, 1, 1, 3, 6, 8], "rpm": [1600, 2000, 2400, 2800, 3200, 3600, 4000, 4400, 4900, 5400], "problem": ""},
          "clocks": {"high": {"core": 300, "mem": 1500}}}
DESKTOP = dict(V14, calibration=None, laptop={"name": "Gigabyte A520I AC", "type": "Default string", "bios": "F16", "legion": False, "kind": "desktop"}, driver={"legion": False, "ideapad": False}, mode=None, modes=[],
               battery={"percent": None, "state": None, "charger": None, "watts": None, "health": None}, battery_details=None, sensors={"cpu_temp": 44, "gpu_temp": None, "fans": []},
               switches=dict(off, power_limits={"available": False, "on": None}, auto_close={"available": True, "on": False}))
DOWN = {"service": "not running", "ok": False, "error": "the service isn't running: sudo systemctl enable --now computer-manager.service"}


def item(id, title, status, detail, fix=None, manual="", optional=False, guide=""):
    return {"id": id, "title": title, "status": status, "detail": detail, "manual": manual, "guide": guide, "optional": optional, "preference": False, "ignored": False,
            "fix": fix and {"summary": fix, "commands": ["sudo pacman -S --needed vlc"], "edits": False, "danger": "", "after": ""}}


RESULTS = [item("updates", "System updates", "warn", "12 updates are waiting.", "Installed the waiting updates"), item("reboot", "Restart", "ok", "No restart needed."),
           item("step:speakers", "Speakers stay awake", "fail", "the service isn't running", "Speakers stay awake", guide="fix-log"),
           item("step:eden", "Eden emulator", "fail", "Eden isn't installed", "Eden emulator", optional=True),
           item("secure-boot", "Secure Boot", "warn", "Secure Boot is off.", manual="Switch it on in the BIOS setup."), item("camera", "Camera", "skip", "Switched off.")]
JOBS = {"check": {"kind": "check", "title": "Checking this computer", "running": False, "step": 6, "of": 6, "line": "", "rc": 0}}
TEST = {"missing": ["cpu", "gpu", "ram"], "known": True, "stage": "Finished", "left": 0, "total": 0, "sample": {"cpu_temp": 91, "cpu_mhz": 4100, "gpu_temp": None, "gpu_mhz": None, "gpu_w": None},
        "history": [[50 + min(i, 41), None if i < 60 else 40 + i % 30] for i in range(120)], "words": "Stable, with warnings worth a look. 1 fix from the guide should be applied again.", "overall": "warn",
        "report": "/tmp/report.txt", "reapply": 1, "results": [{"title": "CPU", "status": "ok", "detail": "Stable, max 91°C."}, {"title": "Disk nvme0n1", "status": "warn", "detail": "2 media errors recorded. Keep backups current."}]}
import checkup.engine, checkup.discover
FOUND = [{"id": "aur:pagewright", "text": "AUR app: pagewright"}] + [{"id": i, "text": t} for i, t in checkup.discover.items(json.load(open(os.path.join(ROOT, "machines.json")))["legion-i9"]["extras"])]
SECTIONS = checkup.engine.sections(os.path.join(ROOT, "guides", "legion-i9.md"))


class Harness(QObject):
    def __init__(self, status):
        super().__init__()
        self.status, self.commands, self.n = status, [], 0
    @Slot(str)
    def ran(self, cmd):
        self.commands.append(cmd)
    @Slot(str, result=str)
    def answer(self, cmd):
        if cmd == "computerctl status --json":
            self.n += 1                                  # the processor's counters move on, so there's a load to show
            return json.dumps(dict(self.status, cpu=dict(self.status["cpu"], busy=100 + 30 * self.n, total=1000 + 100 * self.n)) if "cpu" in self.status else self.status)
        if cmd == "computerctl info --json":
            return json.dumps({"ok": True, "device": [{"name": n, "value": v} for n, v in (
                ("Model", "Legion Pro 7 16IRX8H"), ("Machine type", "82WQ"), ("Serial number", "PF0TEST0"), ("BIOS version", "KWCN54WW"),
                ("Processor", "13th Gen Intel Core i9-13900HX"), ("Memory", "31.7 GB usable"), ("Drives", "SAMSUNG MZVL21T0HCLR (1.0 TB), Samsung SSD 980 PRO 2TB (2.0 TB)"))]})
        if cmd.startswith("computerctl engine '"):
            q = json.loads(cmd[len("computerctl engine '"):-len("' --json")].replace("'\\''", "'"))
            self.engine = getattr(self, "engine", []) + [q]
            if q["ask"] == "profiles":
                return json.dumps({"ok": True, "profiles": [{"id": "legion-i9", "label": "Lenovo Legion i9"}, {"id": "hp-17", "label": "HP Laptop 17"}]})
            if q["ask"] == "guide":
                return json.dumps({"ok": True, "path": "/home/me/.local/src/computer-manager/guides/legion-i9.md", "sections": SECTIONS, "shared": True})
            if q["ask"] == "found":
                return json.dumps({"ok": True, "items": FOUND})
            if q["ask"].startswith("plan"):
                return json.dumps({"ok": True, "plan": {"number": 7, "title": "x", "count": len(q.get("ids", [])), "commands": ["sudo pacman -Syu --needed vlc", "systemctl --user enable --now speakers"], "edits": ["Fish greeting: added"],
                                                        "dangers": ["Updates: restart afterwards"], "after": ["Restart."], "previews": [], "password": True}})
            if q["ask"] == "state":
                out = {"ok": True, "machine": {"id": "legion-i9", "label": "Lenovo Legion i9", "name": "", "display": "Lenovo Legion i9", "how": "model", "kind": "laptop", "cpu": "Intel Core i9-13900HX", "maybe": None, "chosen": False, **getattr(self, "machine", {})},
                       "job": getattr(self, "job", JOBS["check"]), "rev": 3, "checked": 1798000000, "test": TEST, "admin": False, "log_end": 2}
                if q["log"] < 2:
                    out.update(log=["$ pacman -Q", "ok"][q["log"]:], log_from=q["log"])
                if q["rev"] != 3:
                    out.update(results=RESULTS, notes=["Found 1 new thing on this computer and added it to its guide: krita"], found=1)
                return json.dumps(out)
            return json.dumps({"ok": True})
        if cmd == "computerctl screen --json":
            return json.dumps({"ok": True, "screen": {"name": "eDP-1", "hz": 240, "rates": [60, 165, 240], "size": "2560 × 1600", "vrr": "automatic"}})
        if cmd.startswith("computerctl updates"):
            return json.dumps({"ok": True, "finished": 0, "with": "Cachy-Update", "updaters": ["Cachy-Update", "paru", "Discover", "pacman"], "known": {"time": 1798000000, "updates": [{"name": "mesa", "old": "26.3.1-1", "new": "26.3.2-1"}, {"name": "org.x.App", "old": "", "new": ""}]},
                               "updates": [{"name": "linux-cachyos", "old": "7.4.1-1", "new": "7.4.2-1"}, {"name": "mesa", "old": "26.3.1-1", "new": "26.3.2-1"}],
                               "history": [{"date": "2026-12-20", "count": 64, "names": ["mesa", "qt6-base", "nvidia-utils"]}, {"date": "2026-12-13", "count": 1, "names": ["firefox"]}]})
        if cmd.startswith("computerctl tuning"):
            return json.dumps(TUNING)
        if cmd.startswith("computerctl automation"):
            return json.dumps({"ok": True, "settings": automation.shown()})
        if cmd == "computerctl self --json":
            return json.dumps({"ok": True, "installed": "0.9.3", "latest": "0.10.0", "available": True, "changes": ["Tuning for the Legion (0.10.0)"]})
        if cmd == "computerctl leftovers --json":
            return json.dumps({"ok": True, "leftovers": [
                {"key": "restart", "ask": "Restart now?", "yes": "Restart", "names": [], "about": "The kernel was updated. Until you restart, things you plug in may not work."},
                {"key": "cache", "ask": "Remove old versions of packages?", "yes": "Remove them", "names": [], "about": "41 saved package files, 2.3 GB. The newest 3 versions of what's installed stay, in case you need to go back."},
                {"key": "orphans", "ask": "Remove packages nothing needs anymore?", "yes": "Remove them", "names": ["go", "meson", "ninja"], "about": "They came along with other packages. Keep them if you use one of them yourself: go, meson, ninja"}]})
        if cmd == "computerctl autoclose --json":
            return json.dumps({"ok": True, "apps": [{"key": "discord", "label": "Discord", "on": True, "running": True}, {"key": "org.mozilla.firefox", "label": "Firefox", "on": False, "running": True}]})
        if cmd.startswith("cat "):
            return "balanced\n"
        if cmd == "computerctl set overdrive off --json":
            return json.dumps({"ok": False, "error": "the laptop accepted the request but didn't change"})
        return json.dumps({"ok": True})


def run(path, status, pages, prefix):
    """Load one QML file; for the app, visit each page. Returns the warnings."""
    warnings = []
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    h = Harness(status)
    engine.rootContext().setContextProperty("harness", h)
    engine.load(QUrl.fromLocalFile(path))
    if not engine.rootObjects():
        return warnings or ["didn't load"], h
    root = engine.rootObjects()[0]
    app = QCoreApplication.instance()
    win = root if isinstance(root, QQuickWindow) else None
    view = None
    if win is None:   # the widget: show it in a view
        engine2 = None
        view = QQuickWindow()
        root.setParentItem(view.contentItem())
        view.resize(int(root.property("width")), int(root.property("height")) + 40)
        view.show()
        win = view
    else:
        win.resize(1280, 900)
    def settle(ms=600):
        t = QTimer(); t.setSingleShot(True); t.start(ms)
        while t.isActive():
            app.processEvents()
    settle(900)
    os.makedirs(SHOTS, exist_ok=True)
    for key in pages:
        if key:
            root.setProperty("page", key)
        settle(700)
        win.grabWindow().save(os.path.join(SHOTS, f"{prefix}-{key or 'main'}.png"))
    if prefix == "app":
        sent = lambda: [c for c in h.commands[n:] if "status" not in c and "info" not in c]
        def click(item):
            QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, item.mapToScene(QPointF(item.property("width") / 2, item.property("height") / 2)).toPoint())
        def all_items(item):
            for c in item.childItems():
                yield c
                yield from all_items(c)
        def seen(name):
            def walk(item):                              # rows of a Repeater are only children on screen, not of the object tree
                for c in item.childItems():
                    yield c
                    yield from walk(c)
            return next(o for o in [*root.findChildren(QObject, name), *(i for i in walk(root.contentItem()) if i.objectName() == name)] if o.property("visible"))
        # a refused change: the switch goes back and the reason shows
        root.setProperty("page", "display"); settle(500)
        n, toggle = len(h.commands), seen("overdrive")
        click(toggle); settle(500)
        if "computerctl set overdrive off --json" not in h.commands[n:]:
            warnings.append("clicking the switch sent " + str(h.commands[n:]))
        if not toggle.property("checked") or "didn't change" not in root.property("error"):
            warnings.append("a refused change isn't shown")
        # the look editor shows the picked look, sends nothing by itself, and a change goes to that look
        root.setProperty("page", "light"); settle(2500)
        win.grabWindow().save(os.path.join(SHOTS, "app-light.png"))
        n, editor = len(h.commands), seen("lightEditor")
        if sent() or editor.property("key") != "sunset" or seen("effectBox").property("currentIndex") != 1:
            warnings.append(f"the look editor didn't open right; sent {sent()}")
        QMetaObject.invokeMethod(editor, "set", Q_ARG("QVariant", "speed"), Q_ARG("QVariant", "2.00"))
        QMetaObject.invokeMethod(editor, "set", Q_ARG("QVariant", "color"), Q_ARG("QVariant", "ff0000"))
        settle(900)
        if sent() != ["computerctl light edit sunset speed=2.00 color=ff0000 --json"]:
            warnings.append(f"the look editor sent {sent()}")
        # keys: a click on W's place chooses W, and coloring sends its light
        n, board = len(h.commands), seen("board")
        u = board.property("u")
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, board.mapToScene(QPointF(3.0 * u, 2.5 * u)).toPoint()); settle(300)
        QMetaObject.invokeMethod(editor, "colorKeys", Q_ARG("QVariant", "00ff00")); settle(400)
        if sent() != ["computerctl light keys sunset 00ff00 43 --json"]:
            warnings.append(f"coloring a key sent {sent()}")
        # recording a macro: a key held at the end is let go, a repeat is ignored
        root.setProperty("page", "macro"); settle(300)
        n, page = len(h.commands), seen("macroPage")
        page.setProperty("key", "4")
        QMetaObject.invokeMethod(page, "start")
        for code, down, ms in ((30, 1, 1000), (30, 1, 1050), (30, 0, 1100), (48, 1, 1250)):
            QMetaObject.invokeMethod(page, "add", Q_ARG("QVariant", code), Q_ARG("QVariant", down), Q_ARG("QVariant", ms))
        settle(200); win.grabWindow().save(os.path.join(SHOTS, "app-recording.png"))
        QMetaObject.invokeMethod(page, "stop", Q_ARG("QVariant", True)); settle(400)
        if sent() != ["computerctl macro set 4 30:1:0,30:0:100,48:1:150,48:0:20 1 --json"]:
            warnings.append(f"recording sent {sent()}")
        # the charts, with five minutes to show
        root.setProperty("history", [{"cpu": 50 + i % 40, "gpu": None if i < 60 else 45 + i % 7, "fan1": 2000 + 20 * i, "fan2": 1900 + 20 * i, "load": i % 100, "battery": 62 - i * 0.02} for i in range(149)])
        root.setProperty("height", 1300); root.setProperty("page", "diagnostics"); settle(2500)
        shot = win.grabWindow(); shot.save(os.path.join(SHOTS, "app-diagnostics.png"))
        for color, what in (("#8fb8ff", "temperature"), ("#34d399", "battery")):
            if not any(shot.pixelColor(x, y).name() == color for x in range(500, 1100, 7) for y in range(200, 1200)):
                warnings.append(f"the {what} chart has no line")
        root.setProperty("height", 900)
        # tuning: a change waits for Apply, and Undo really shows the old state again
        root.setProperty("page", "tuning"); settle(400)
        use = seen("tune-cpu_short-use"); click(use); settle(300)
        if not seen("tune-cpu_short-slider") or not use.property("checked"):
            warnings.append("switching a limit on didn't show its slider")
        same = seen("tune-cpu_short-use"); settle(3500)                  # over a refresh
        if seen("tune-cpu_short-use") is not same or not same.property("checked"):
            warnings.append("a refresh rebuilt the sliders or lost the change")
        click(seen("tune-undo")); settle(300)
        if use.property("checked"):
            warnings.append("Undo left the switch on")
        click(seen("tune-full")); settle(200)
        click(use); settle(200); h.commands = []; click(seen("tune-apply")); settle(300)
        if not any("tuning set" in c and '"cpu_short":162' in c for c in h.commands):
            warnings.append("Apply sent " + str(h.commands))
        if not any('"gpu_base":150' in c for c in h.commands):
            warnings.append("Full power didn't come along: " + str(h.commands))
        # My setup: optional fixes start unticked, nothing is applied before the plan is confirmed, and then only that plan
        root.setProperty("page", "setup"); settle(600); h.engine = []
        click(seen("setupAll")); settle(500); win.grabWindow().save(os.path.join(SHOTS, "app-plan.png"))
        if [q for q in h.engine if q["ask"] != "state"] != [{"ask": "plan", "ids": ["updates", "step:speakers"]}]:
            warnings.append(f"setting up asked {h.engine}")
        h.engine = []; click(seen("planApply")); settle(400)
        if {"ask": "apply", "number": 7} not in h.engine:
            warnings.append(f"confirming asked {h.engine}")
        h.job = dict(JOBS["check"], kind="apply", title="Setting up", running=True, step=2, of=5, line="sudo pacman -Syu"); settle(500)
        root.setProperty("page", "home"); root.setProperty("page", "setup"); settle(1500); h.engine = []; settle(2300)
        win.grabWindow().save(os.path.join(SHOTS, "app-applying.png"))
        if len(h.engine) < 2:
            warnings.append("the page doesn't follow a running job")
        root.close(); settle(400); win.grabWindow().save(os.path.join(SHOTS, "app-closing.png"))
        if not root.property("visible") or {"ask": "quit"} in h.engine:
            warnings.append("closing while fixes are applied didn't ask first")
        # a computer without a guide
        h.machine = {"id": "unknown", "display": "ASUS ROG Strix G16", "label": "ASUS ROG Strix G16", "how": "", "maybe": {"id": "legion-i9", "label": "Lenovo Legion i9"}}
        h.job = JOBS["check"]; settle(1500); win.grabWindow().save(os.path.join(SHOTS, "app-other-computer.png")); h.machine = {}
        # what was found: the search narrows the list, and a tick stays while it's out of sight
        h.job = JOBS["check"]; settle(1200)
        page = root.findChild(QObject, "setupPage")
        page.setProperty("foundItems", FOUND); settle(500)
        box = seen("foundSearch"); box.setProperty("text", " Pagewright AUR "); settle(400)
        shown = page.property("foundShown"); shown = shown.toVariant() if hasattr(shown, "toVariant") else shown
        if shown != ["aur:pagewright"]:
            warnings.append(f"searching showed {shown}")
        row = [i for i in all_items(root.contentItem()) if i.property("text") == "AUR app: pagewright" and i.isVisible() and i.property("checkable")][0]
        click(row); settle(200); win.grabWindow().save(os.path.join(SHOTS, "app-found-search.png"))
        box.setProperty("text", "libre"); settle(300); box.setProperty("text", ""); settle(300)
        win.grabWindow().save(os.path.join(SHOTS, "app-found.png"))
        h.engine = []; click(seen("foundTake")); settle(300)
        if {"ask": "forget", "ids": ["aur:pagewright"]} not in h.engine:
            warnings.append(f"taking one out asked {h.engine}")
        # the guide opens at a section
        h.job = JOBS["check"]; settle(1200)
        QMetaObject.invokeMethod(root, "openGuide", Q_ARG("QVariant", SECTIONS[-1]["anchors"][-1])); settle(900)
        win.grabWindow().save(os.path.join(SHOTS, "app-guide-jump.png"))
        if seen("guideText").property("contentY") < 1000:
            warnings.append("the guide didn't jump to the section")
        # calibrating: explained first, started by the second press
        root.setProperty("height", 1300); root.setProperty("page", "power"); settle(600); n = len(h.commands)
        click(seen("calStart")); settle(300); win.grabWindow().save(os.path.join(SHOTS, "app-calibrate.png"))
        if any("calibrate" in c for c in h.commands[n:]):
            warnings.append("one press already started the calibration")
        click(seen("calAuto")); settle(300)
        if "computerctl calibrate auto off --json" not in h.commands[n:]:
            warnings.append(f"the run-down switch ran {h.commands[n:]}")
        click(seen("calStart")); settle(400)
        if "computerctl calibrate start --json" not in h.commands[n:]:
            warnings.append(f"calibrating ran {h.commands[n:]}")
        h.status = BATTERY; root.refresh() if hasattr(root, "refresh") else None; settle(2600); win.grabWindow().save(os.path.join(SHOTS, "app-calibrating.png"))
        sheet = [i for i in all_items(root.contentItem()) if i.isVisible() and i.property("contentY") is not None and (i.property("contentHeight") or 0) > 1300]
        for i in sheet: i.setProperty("contentY", i.property("contentHeight") - i.property("height"))
        settle(500); win.grabWindow().save(os.path.join(SHOTS, "app-live.png"))
        root.setProperty("height", 900); settle(300)
        # search
        box = seen("search"); box.setProperty("text", "refresh rate"); QMetaObject.invokeMethod(box, "accepted"); settle(200)
        if root.property("page") != "display":
            warnings.append("searching for the refresh rate led to " + root.property("page"))
        h.commands = [c for c in h.commands if "status" in c]
    engine.rootContext().setContextProperty("harness", h)
    for o in engine.rootObjects():
        o.deleteLater()
    app.sendPostedEvents(None, 52)
    return warnings, h


ALL = ["home", "performance", "tuning", "power", "display", "sound", "input", "light", "macro", "setup", "test", "guide", "updates", "diagnostics", "automation", "details"]
PAGES = {"app": ALL, "app-busy": ["home", "performance"], "app-v14": ["home", "performance", "power", "input"], "app-v14-problem": ["performance"],
         "app-msi": ["home", "performance", "power", "sound", "input", "light"], "app-msi-no-driver": ["home"], "app-battery": ["performance", "power"], "app-9i": ["home", "performance", "automation", "power", "input"], "app-desktop": ["home", "performance", "input", "display"], "app-down": ["setup", "home"]}
READS = ("engine", "status", "info", "screen", "updates", "leftovers", "autoclose", "tuning --json", "automation --json", "self --json")       # commands that only look


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    if os.environ.get("ICONS"):                          # a folder with an icon theme called breeze, for screenshots with icons
        QIcon.setThemeSearchPaths([os.environ["ICONS"]]); QIcon.setThemeName("breeze")
    failed = False
    main, widget = os.path.join(ROOT, "app", "qml", "Main.qml"), os.path.join(ROOT, "plasmoid", "contents", "ui", "main.qml")
    for path, status, name in ((main, STATUS, "app"), (main, BUSY, "app-busy"), (main, DOWN, "app-down"), (main, V14, "app-v14"), (main, BATTERY, "app-battery"), (widget, BATTERY, "widget-battery"), (main, DESKTOP, "app-desktop"), (main, V14_PROBLEM, "app-v14-problem"), (main, NINE, "app-9i"), (main, MSI, "app-msi"), (main, MSI_NO_DRIVER, "app-msi-no-driver"), (widget, MSI, "widget-msi"),
                               (widget, STATUS, "widget"), (widget, BUSY, "widget-busy"), (widget, DOWN, "widget-down")):
        w, h = run(path, status, PAGES[name] if name in PAGES else [""], name)
        changed = [c for c in h.commands if c.startswith("computerctl") and not any(c.startswith(f"computerctl {r}") for r in READS)]
        print(f"{name}: {len(w)} warnings, changes sent without a click: {changed}")
        for x in w: print("  ", x)
        failed |= bool(w) or bool(changed)
    sys.exit(1 if failed else 0)
