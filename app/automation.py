"""The settings of the Legion's three scripts (legion-system, legion-power, legion-session), for the Automation page. They
stay NAME=value lines in the scripts' own settings files, so changes made by hand and in the app are the same thing."""
import os
from moves import SETTING, settings, value

ROOT = os.environ.get("LAPTOP_CONTROL_ROOT", "")
HOME = os.environ.get("LAPTOP_CONTROL_HOME", os.path.expanduser("~"))
CONF = f"{ROOT}/etc/laptop-control"
GHZ, YES = "GHz", "yes"
# script: [(name, kind, label, explanation, lowest, highest)]; speeds are kHz in the file, GHz here
TABLE = {
    "legion-system": [
        ("QUIET_CAP", GHZ, "Quiet: CPU speed limit", "Turbo is off in this mode too.", 0.8, 5.4),
        ("BALANCED_CAP", GHZ, "Balanced: CPU speed limit", "", 0.8, 5.4),
        ("RED_PL1", "W", "Performance: CPU power", "Kept at least this high on the charger, because the laptop's own value is low. 0 leaves it alone.", 0, 157),
        ("PERF_BOOST", YES, "Performance: faster fans while hot", "", None, None),
        ("BOOST_ON", "°C", "Faster fans from", "CPU or graphics card.", 60, 95),
        ("BOOST_OFF", "°C", "Back to normal at", "Both have to be this cool again.", 50, 90),
        ("PERF_FULLSPEED", YES, "Performance: fans always at full speed", "Loud.", None, None),
        ("FAN_CONTROL", YES, "Change the fans per mode", "Off leaves them to the firmware.", None, None),
        ("SYNC_PROFILE", YES, "KDE's power profile follows Fn+Q", "", None, None),
        ("POWERD_ON_AC", YES, "Dynamic Boost on the charger only", "Shifts power between the CPU and the RTX. On battery it would keep the RTX awake.", None, None),
        ("DGPU_WAKE", YES, "Bring the RTX back when it's missing", "At startup and after sleep.", None, None),
        ("HDMI_AUTO", YES, "RTX HDMI audio follows a plugged-in display", "", None, None),
        ("TUNABLES", YES, "Save power on battery", "The switches below.", None, None),
    ],
    "legion-power": [
        ("PCI_RPM", YES, "Let idle devices sleep", "The one that saves the most.", None, None),
        ("AUDIO_PS", YES, "Let the sound chip sleep", "Switch it off if sound starts with a pop.", None, None),
        ("WRITEBACK", YES, "Write to the drive less often", "", None, None),
        ("NVME_RPM", YES, "Let the drives sleep deeper", "Some Samsung drives have had trouble with this.", None, None),
        ("USB_RPM", YES, "Let USB devices sleep", "Can cost you the first key press.", None, None),
    ],
    "legion-session": [
        ("AUTO_CALL", YES, "Headset call mode", "When Discord or Zoom uses the microphone.", None, None),
        ("AUTO_HDMI", YES, "Sound follows the TV", "", None, None),
        ("STEAM_WATCH", YES, "Steam on the right graphics card", "Restarts Steam when the charger changes and no game runs.", None, None),
        ("MENU_WATCH", YES, "New games start on the right graphics card", "", None, None),
        ("HEAL_CONFIGS", YES, "Repair missing sound settings", "", None, None),
        ("UPDATE_DAYS", "days", "Remind me of updates every", "", 1, 60),
    ],
}


def conf(script):
    return f"{HOME}/.config/laptop-control/{script}.conf" if script == "legion-session" else f"{CONF}/{script}.conf"


def text(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def current(script, folder):
    """{name: value as text}: the script's own, with the settings file on top"""
    now = {k: value(v) for k, v in settings(text(f"{folder}/{script}")).items()}
    for line in text(conf(script)).splitlines():
        m = SETTING.match(line.strip())
        if m:
            now[m[1]] = value(m[2])
    return now


def shown(folder):
    """[{"script", "name", "kind", "label", "about", "low", "high", "value", "normal"}] for the app"""
    out = []
    for script, rows in TABLE.items():
        now, normal = current(script, folder), {k: value(v) for k, v in settings(text(f"{folder}/{script}")).items()}
        for name, kind, label, about, low, high in rows:
            if name in now:
                out.append(dict(script=script, name=name, kind=kind, label=label, about=about, low=low, high=high,
                                value=out_of_file(kind, now[name]), normal=out_of_file(kind, normal.get(name, now[name]))))
    return out


def out_of_file(kind, v):
    if kind == YES:
        return v == "yes"
    try:
        return int(v) / 1e6 if kind == GHZ else int(v)
    except ValueError:
        return None


def entry(script, name):
    return next((r for r in TABLE.get(script, []) if r[0] == name), None)


def new_text(script, name, new, folder):
    """The settings file with one value changed; everything else in it stays. ValueError with a sentence if it can't be."""
    row = entry(script, name)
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
        both = {**current(script, folder), name: word}
        if int(both["BOOST_OFF"]) >= int(both["BOOST_ON"]):
            raise ValueError("the fans have to go back to normal at a lower temperature than they speed up at")
    if name == "RED_PL1" and 0 < new < 55:
        raise ValueError("less than 55 W makes no sense here; 0 leaves it alone")
    had = text(conf(script)) or "# Your settings, read after the script's own. Same names as at the top of the script.\n"
    keep = [l for l in had.splitlines() if not ((m := SETTING.match(l.strip())) and m[1] == name)]
    return "\n".join(keep + [f"{name}={word}"]) + "\n"


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        f.write(content)
    os.replace(path + ".new", path)
