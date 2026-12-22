"""Load the Laptop Control app and widget offscreen with stub org.kde modules and a fake service status, visit every
page, and fail on any QML warning. Screenshots go to tests/qml/shots/. Needs PySide6 (not on the target machine:
this is a development check). Run: python3 tests/qml/render.py"""
import json, os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QObject, Slot, QUrl, QTimer, QCoreApplication
from PySide6.QtGui import QGuiApplication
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
    "service": "running", "version": "0.8.0", "vantage": False,
    "laptop": {"name": "Legion Pro 7 16IRX8H", "type": "82WQ", "bios": "KWCN54WW", "legion": True},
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
BUSY = dict(STATUS, mode="custom", vantage=True, rtx="active", graphics={"available": True, "mode": "hybrid", "pending": "discrete"},
            sensors={"cpu_temp": 88, "gpu_temp": 74, "fans": [{"name": "Fan 1", "rpm": 7000}, {"name": "Fan 2", "rpm": 7100}]},
            switches=dict(STATUS["switches"], overdrive={"available": False, "on": None},
                          fan_full={"available": True, "on": True, "returns_to": "performance"}))
V14 = dict(STATUS, laptop={"name": "Lenovo V14 G5 IRL", "type": "83HD", "bios": "", "legion": False}, rtx=None,
           driver={"legion": False, "ideapad": True}, modes=["quiet", "balanced", "performance"],
           graphics={"available": False, "mode": None, "pending": None}, sensors={"cpu_temp": 47, "gpu_temp": None, "fans": []},
           switches={k: dict(v, available=k in ("charge_limit", "fn_lock", "usb_charging")) for k, v in STATUS["switches"].items()})
del V14["light"]
V14["switches"]["power_limits"] = {"available": True, "on": True, "watts": 18, "range": [16, 18], "problem": ""}
V14_PROBLEM = dict(V14, mode="performance", switches=dict(V14["switches"], power_limits={"available": True, "on": False, "watts": 18, "range": None, "problem": "not a data vault"}))
off = {k: {"available": False, "on": None} for k in STATUS["switches"]}
MSI = dict(V14, laptop={"name": "MSI GF75 Thin 10SCXR", "type": "MS-17F4", "bios": "E17F4IMS.10F", "legion": False}, msi=True, rtx="suspended", mode="turbo",
           driver={"legion": False, "ideapad": False, "msi": True}, modes=["quiet", "balanced", "performance", "turbo"],
           kbd_backlight={"available": True, "level": 2, "max": 3},
           sensors={"cpu_temp": 58, "gpu_temp": None, "fans": [{"name": "CPU fan", "rpm": 3100}, {"name": "GPU fan", "rpm": 0}]},
           switches=dict(off, power_limits={"available": False, "on": None}, charge_limit={"available": True, "on": True, "level": 60},
                         camera={"available": True, "on": True}, fan_full={"available": True, "on": False, "returns_to": None},
                         fn_left={"available": True, "on": True}, speaker_tuning={"available": True, "on": True}))
MSI_NO_DRIVER = dict(MSI, driver={"legion": False, "ideapad": False, "msi": False}, mode=None, modes=[], kbd_backlight={"available": False, "level": None, "max": 0},
                     switches=off, sensors={"cpu_temp": 58, "gpu_temp": None, "fans": []})
DOWN = {"service": "not running", "ok": False, "error": "the service isn't running: sudo systemctl enable --now laptop-control.service"}


class Harness(QObject):
    def __init__(self, status):
        super().__init__()
        self.status, self.commands = status, []
    @Slot(str)
    def ran(self, cmd):
        self.commands.append(cmd)
    @Slot(str, result=str)
    def answer(self, cmd):
        if cmd == "laptopctl status --json":
            return json.dumps(self.status)
        if cmd.startswith("cat "):
            return "balanced\n"
        if cmd == "laptopctl set overdrive off --json":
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
        win.resize(700, 1000)
    def settle(ms=600):
        t = QTimer(); t.setSingleShot(True); t.start(ms)
        while t.isActive():
            app.processEvents()
    settle(900)
    os.makedirs(SHOTS, exist_ok=True)
    for key in pages:
        if key:
            root.setProperty("tabKey", key)
        settle(500)
        win.grabWindow().save(os.path.join(SHOTS, f"{prefix}-{key or 'main'}.png"))
    if prefix == "app":          # a refused change: the switch goes back and the reason shows
        toggle = root.findChild(QObject, "overdrive")
        middle = toggle.mapToScene(QPointF(toggle.property("width") / 2, toggle.property("height") / 2)).toPoint()
        n = len(h.commands)
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, middle)
        settle(500)
        if "laptopctl set overdrive off --json" not in h.commands[n:]:
            warnings.append("clicking the switch sent " + str(h.commands[n:]))
        if not toggle.property("checked") or "didn't change" not in root.property("error"):
            warnings.append("a refused change isn't shown")
        h.commands = h.commands[:n]
        # the look editor: opens on the picked look, sends nothing by itself, and a change goes to that look
        dialog = root.findChild(QObject, "lightDialog")
        QMetaObject.invokeMethod(dialog, "show")
        settle(900)
        win.grabWindow().save(os.path.join(SHOTS, "app-light.png"))
        sent = [c for c in h.commands[n:] if "status" not in c]
        if sent or not dialog.property("visible") or root.findChild(QObject, "effectBox").property("currentIndex") != 1:
            warnings.append(f"the look editor didn't open right; sent {sent}")
        QMetaObject.invokeMethod(dialog, "set", Q_ARG("QVariant", "speed"), Q_ARG("QVariant", "2.00"))
        QMetaObject.invokeMethod(dialog, "set", Q_ARG("QVariant", "color"), Q_ARG("QVariant", "ff0000"))
        settle(900)
        sent = [c for c in h.commands[n:] if "status" not in c]
        if sent != ["laptopctl light edit sunset speed=2.00 color=ff0000 --json"]:
            warnings.append(f"the look editor sent {sent}")
        h.commands = h.commands[:n]
    engine.rootContext().setContextProperty("harness", h)
    for o in engine.rootObjects():
        o.deleteLater()
    app.sendPostedEvents(None, 52)
    return warnings, h


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    failed = False
    main, widget = os.path.join(ROOT, "app", "qml", "Main.qml"), os.path.join(ROOT, "plasmoid", "contents", "ui", "main.qml")
    for path, status, name in ((main, STATUS, "app"), (main, BUSY, "app-busy"), (main, DOWN, "app-down"), (main, V14, "app-v14"), (main, V14_PROBLEM, "app-v14-problem"), (main, MSI, "app-msi"), (main, MSI_NO_DRIVER, "app-msi-no-driver"), (widget, MSI, "widget-msi"),
                               (widget, STATUS, "widget"), (widget, BUSY, "widget-busy"), (widget, DOWN, "widget-down")):
        w, h = run(path, status, [""], name)
        changed = [c for c in h.commands if c.startswith("laptopctl") and "status" not in c]
        print(f"{name}: {len(w)} warnings, changes sent without a click: {changed}")
        for x in w: print("  ", x)
        failed |= bool(w) or bool(changed)
    sys.exit(1 if failed else 0)
