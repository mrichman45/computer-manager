"""The parts of Computer Manager that run in your own session. One service (computer-manager-session) starts and watches them;
this has the list and the on/off settings, for that service and for computerctl. Until 0.11.0 each was a service of its own."""
import json, os

HOME = os.environ.get("COMPUTER_MANAGER_HOME", os.path.expanduser("~"))
LIB = os.environ.get("COMPUTER_MANAGER_LIB", "/usr/lib/computer-manager")
FILE = f"{HOME}/.config/computer-manager/session.json"
UNITS = f"{HOME}/.config/systemd/user"
UNIT = "computer-manager-session.service"
# key: (command, only on a Legion, start again even after a normal end, settings file that needs a restart)
PARTS = {
    "lenovo_keys": (["python3", f"{LIB}/legion/legion-fn"], True, False, None),
    "keyboard_light": (["python3", f"{LIB}/legion/keyboard-light", "run"], True, False, None),
    "legion_session": ([f"{LIB}/legion/legion-session"], True, True, f"{HOME}/.config/computer-manager/legion-session.conf"),
    "auto_close": (["python3", f"{LIB}/auto-close"], False, False, None),
}
ONLY_16IRX8H = ("keyboard_light",)            # that laptop's keyboard (ITE 048d:c988)
OLD = {"lenovo_keys": ("graphical-session.target", "laptop-control-fn.service"), "keyboard_light": ("graphical-session.target", "laptop-control-light.service"),
       "legion_session": ("default.target", "legion-session.service"), "auto_close": ("graphical-session.target", "laptop-control-autoclose.service")}


def old_link(key):
    return f"{UNITS}/{OLD[key][0]}.wants/{OLD[key][1]}"


def own_copy(key):
    """Checkup's service of the same name, from before `computerctl transfer`: that one still does the work"""
    return os.path.exists(f"{UNITS}/{OLD[key][1]}")


def load():
    """{key: on}. A part that has no setting yet was on if its old service was enabled."""
    try:
        with open(FILE) as f:
            now = json.load(f)
    except (OSError, ValueError):
        now = {}
    if not isinstance(now, dict):
        now = {}
    return {k: now[k] if isinstance(now.get(k), bool) else os.path.lexists(old_link(k)) and not own_copy(k) for k in PARTS}


def save(settings):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE + ".new", "w") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    os.replace(FILE + ".new", FILE)


def set_part(key, on):
    save(dict(load(), **{key: on}))
