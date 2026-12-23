"""The settings of the Legion's automation, for power.py, the headset script and the Automation page. NAME=value lines in two
files, so changes made by hand and in the app are the same thing: /etc/computer-manager/automation.conf for power modes and
battery, ~/.config/computer-manager/legion-session.conf for what runs in your session."""
import os
from moves import SETTING, settings, value

ROOT = os.environ.get("COMPUTER_MANAGER_ROOT", "")
HOME = os.environ.get("COMPUTER_MANAGER_HOME", os.path.expanduser("~"))
CONF = f"{ROOT}/etc/computer-manager/automation.conf"
SESSION_CONF = f"{HOME}/.config/computer-manager/legion-session.conf"
SESSION_SCRIPT = os.environ.get("COMPUTER_MANAGER_LIB", "/usr/lib/computer-manager") + "/legion/legion-session"
OLD_CONFS = [f"{ROOT}/etc/computer-manager/{n}.conf" for n in ("legion-system", "legion-power")]        # until 0.11.0
SYSTEM = dict(QUIET_CAP="2200000", BALANCED_CAP="3800000", RED_PL1="125", PERF_BOOST="yes", BOOST_ON="80", BOOST_OFF="75", PERF_FULLSPEED="no",
              FAN_CONTROL="yes", SYNC_PROFILE="yes", POWERD_ON_AC="yes", DGPU_WAKE="yes", WAKE_ALWAYS="no", HDMI_AUTO="yes", TUNABLES="yes",
              PCI_RPM="yes", AUDIO_PS="yes", WRITEBACK="yes", NVME_RPM="no", USB_RPM="no", SKIP_DRIVERS="nvidia nvidia_drm",
              DESKTOP_USER="", USER_UNITS="")
GHZ, YES = "GHz", "yes"
# group: [(name, kind, label, explanation, lowest, highest)]; speeds are kHz in the file, GHz here
TABLE = {
    "modes": [
        ("QUIET_CAP", GHZ, "Quiet: CPU speed limit", "Turbo is off in this mode too.", 0.8, 5.4),
        ("BALANCED_CAP", GHZ, "Balanced: CPU speed limit", "", 0.8, 5.4),
        ("RED_PL1", "W", "Performance: CPU power", "Kept at least this high on the charger, because the laptop's own value is low. 0 leaves it alone.", 0, 157),
        ("PERF_BOOST", YES, "Performance and Custom: faster fans while hot", "Quiet while cool, about 5600 rpm while hot.", None, None),
        ("BOOST_ON", "°C", "Faster fans from", "CPU or graphics card, for a few seconds in a row.", 60, 95),
        ("BOOST_OFF", "°C", "Back to normal at", "Both have to stay this cool for half a minute, so the fans don't keep changing.", 50, 90),
        ("PERF_FULLSPEED", YES, "Performance: fans always at full speed", "Loud.", None, None),
        ("FAN_CONTROL", YES, "Change the fans per mode", "Off leaves them to the firmware.", None, None),
        ("SYNC_PROFILE", YES, "KDE's power profile follows Fn+Q", "", None, None),
        ("POWERD_ON_AC", YES, "Dynamic Boost on the charger only", "Shifts power between the CPU and the RTX. On battery it would keep the RTX awake.", None, None),
        ("DGPU_WAKE", YES, "Bring the RTX back when it's missing", "At startup and after sleep.", None, None),
        ("HDMI_AUTO", YES, "RTX HDMI audio follows a plugged-in display", "", None, None),
        ("TUNABLES", YES, "Save power on battery", "The switches below.", None, None),
    ],
    "battery": [
        ("PCI_RPM", YES, "Let idle devices sleep", "The one that saves the most.", None, None),
        ("AUDIO_PS", YES, "Let the sound chip sleep", "Switch it off if sound starts with a pop.", None, None),
        ("WRITEBACK", YES, "Write to the drive less often", "", None, None),
        ("NVME_RPM", YES, "Let the drives sleep deeper", "Some Samsung drives have had trouble with this.", None, None),
        ("USB_RPM", YES, "Let USB devices sleep", "Can cost you the first key press.", None, None),
    ],
    "session": [
        ("AUTO_CALL", YES, "Headset call mode", "When Discord or Zoom uses the microphone.", None, None),
        ("AUTO_HDMI", YES, "Sound follows the TV", "", None, None),
        ("STEAM_WATCH", YES, "Steam on the right graphics card", "Restarts Steam when the charger changes and no game runs.", None, None),
        ("MENU_WATCH", YES, "New games start on the right graphics card", "", None, None),
        ("HEAL_CONFIGS", YES, "Repair missing sound settings", "", None, None),
        ("UPDATE_DAYS", "days", "Remind me of updates every", "", 1, 60),
    ],
}


def text(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def values(content):
    return {m[1]: value(m[2]) for m in (SETTING.match(l.strip()) for l in content.splitlines()) if m}


def normal(group):
    return {k: value(v) for k, v in settings(text(SESSION_SCRIPT)).items()} if group == "session" else SYSTEM


def current(group):
    """{name: value as text}: the normal ones, with the settings file on top"""
    return {**normal(group), **values(text(SESSION_CONF if group == "session" else CONF))}


def take_over():
    """The two files of 0.10.0 and older -> one"""
    old = [p for p in OLD_CONFS if os.path.exists(p)]
    if old and not os.path.exists(CONF):
        write(CONF, "".join(text(p).rstrip("\n") + "\n" for p in old))
    if os.path.exists(CONF):
        for p in old:
            os.unlink(p)


def shown():
    """[{"group", "name", "kind", "label", "about", "low", "high", "value", "normal"}] for the app"""
    out = []
    for group, rows in TABLE.items():
        now, usual = current(group), normal(group)
        for name, kind, label, about, low, high in rows:
            if name in now:
                out.append(dict(group=group, name=name, kind=kind, label=label, about=about, low=low, high=high,
                                value=out_of_file(kind, now[name]), normal=out_of_file(kind, usual.get(name, now[name]))))
    return out


def out_of_file(kind, v):
    if kind == YES:
        return v == "yes"
    try:
        return int(v) / 1e6 if kind == GHZ else int(v)
    except ValueError:
        return None


def entry(name):
    """(group, row) of a setting"""
    return next(((g, r) for g, rows in TABLE.items() for r in rows if r[0] == name), (None, None))


def new_text(name, new):
    """The settings file with one value changed; everything else in it stays. ValueError with a sentence if it can't be."""
    group, row = entry(name)
    if not row:
        raise ValueError("there's no such setting")
    _, kind, label, _, low, high = row
    if kind == YES:
        if not isinstance(new, bool):
            raise ValueError("the value has to be on or off")
        word = "yes" if new else "no"
    else:
        if isinstance(new, bool) or not isinstance(new, (int, float)) or not low <= new <= high or (kind != GHZ and new != int(new)):
            raise ValueError(f"{label} goes from {low} to {high} {kind}")
        word = str(round(new * 10) * 100000 if kind == GHZ else int(new))
    if name in ("BOOST_ON", "BOOST_OFF"):
        both = {**current(group), name: word}
        if int(both["BOOST_OFF"]) >= int(both["BOOST_ON"]):
            raise ValueError("the fans have to go back to normal at a lower temperature than they speed up at")
    if name == "RED_PL1" and 0 < new < 55:
        raise ValueError("less than 55 W makes no sense here; 0 leaves it alone")
    had = text(SESSION_CONF if group == "session" else CONF) or "# Your settings, on top of Computer Manager's own.\n"
    keep = [l for l in had.splitlines() if not ((m := SETTING.match(l.strip())) and m[1] == name)]
    return "\n".join(keep + [f"{name}={word}"]) + "\n"


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        f.write(content)
    os.replace(path + ".new", path)
