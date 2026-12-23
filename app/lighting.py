"""Keyboard lighting (Legion only): the looks and their settings file, shared by computerctl and legion/keyboard-light.

~/.config/computer-manager/keyboard.toml   the looks (it was keyfx's config.toml, same format)
~/.config/computer-manager/keyboard-look   the look that's picked
Standard library only."""
import json, os, re, subprocess, tomllib

HOME = os.environ.get("COMPUTER_MANAGER_HOME", os.path.expanduser("~"))
DIR = f"{HOME}/.config/computer-manager"
CONFIG, CURRENT = f"{DIR}/keyboard.toml", f"{DIR}/keyboard-look"
STATE = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/computer-manager-light.json"      # written by keyboard-light

EFFECTS = {"wave": "Wave", "breathing": "Breathing", "rainbow": "Rainbow", "colorshift": "Color shift",
           "static": "Static", "visualizer": "Music visualizer", "off": "Off"}
REACTIVE = ("off", "glow", "ripple")
BASE = {"effect": "wave", "color": "#00aaff", "color2": "#6a00ff", "speed": 1.0, "brightness": 1.0,
        "reactive": "glow", "reactive_color": "#ffffff", "fade": 0.6}
# looks that aren't picked but come on by themselves, and the section each one is in
SPECIAL = {"auto": ("Default", "default"), "battery": ("On battery", "battery"), "game": ("While a game runs", "game")}
DEFAULT_CYCLE = ["auto", "wave", "breathing", "rainbow", "colorshift", "static", "visualizer", "off"]
LIMITS = {"speed": (0.1, 4.0), "brightness": (0.05, 1.0), "fade": (0.1, 5.0)}

DEFAULT_CONFIG = """\
# Keyboard lighting, for Computer Manager. Changed in the app, or here: the keyboard follows within 2 seconds.
#
# effect: static | breathing | wave | colorshift | rainbow | visualizer | off
# color / color2: "#rrggbb" (breathing fades between them)   speed: 1.0 = normal   brightness: 0.0 - 1.0
# reactive: off | glow (the key you press lights up) | ripple (a ring spreads from it)
# reactive_color: "#rrggbb", or "rainbow" for another colour each press   fade: seconds until it's gone
# follow_kde: KDE's Keyboard Backlight slider dims the lighting

[default]
effect = "wave"
color = "#00aaff"
color2 = "#6a00ff"
speed = 1.0
brightness = 1.0
reactive = "glow"
reactive_color = "#ffffff"
fade = 0.6
follow_kde = true

# On battery, while the picked look is "auto". A still colour uses the least power.
[battery]
effect = "static"

# While a Steam game runs. One game only: [games.1245620], its number from the store page.
[game]
effect = "static"
color = "#ff3000"
reactive = "ripple"
reactive_color = "#ffd000"

# What Fn+Space steps through. "auto" is [default]; an effect's name works, and so does a look of your own: [looks.NAME]
[cycle]
looks = ["auto", "wave", "breathing", "rainbow", "colorshift", "static", "visualizer", "off"]

# next-look | prev-look | app (Computer Manager) | overview | calculator | off | "command:..."
# Fn+F12 is a Calculator key, which Plasma opens by itself.
[fn]
space = "next-look"
f9 = "app"
f11 = "overview"
f12 = "off"
"""


# ---------- the file ----------

def toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(round(v, 3))
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(map(toml_value, v)) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{toml_key(k)} = {toml_value(x)}" for k, x in v.items()) + " }"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    raise ValueError(f"can't save {v!r}")


def toml_key(k):
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k, ensure_ascii=False)


def toml_dump(data):
    out = ["# Keyboard lighting, written by Computer Manager. You can edit it by hand too."]
    top = {k: v for k, v in data.items() if not isinstance(v, dict)}
    out += [f"{toml_key(k)} = {toml_value(v)}" for k, v in top.items()]

    def table(name, d):
        plain = {k: v for k, v in d.items() if not isinstance(v, dict)}
        if plain or not d:
            out.extend(["", f"[{name}]", *(f"{toml_key(k)} = {toml_value(v)}" for k, v in plain.items())])
        for k, v in d.items():
            if isinstance(v, dict):
                table(f"{name}.{toml_key(k)}", v)

    for k, v in data.items():
        if isinstance(v, dict):
            table(toml_key(k), v)
    return "\n".join(out) + "\n"


def replace(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)


def load():
    """The settings, or the defaults if there's no file yet. Raises ValueError if the file has a mistake in it."""
    if not os.path.exists(CONFIG):
        return tomllib.loads(DEFAULT_CONFIG)
    with open(CONFIG, "rb") as f:
        return tomllib.load(f)


def save(data):
    text = toml_dump(data)
    tomllib.loads(text)                                  # never save what can't be read back
    if os.path.exists(CONFIG) and not os.path.exists(CONFIG + ".orig"):       # the comments go; keep the first one
        with open(CONFIG) as f:
            replace(CONFIG + ".orig", f.read())
    replace(CONFIG, text)


# ---------- the looks ----------

def section(data, *names):
    for n in names:
        data = data.get(n) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def cycle(data):
    looks = section(data, "cycle").get("looks")
    return [str(x) for x in looks] if isinstance(looks, list) and looks else list(DEFAULT_CYCLE)


def label(name):
    return SPECIAL[name][0] if name in SPECIAL else EFFECTS.get(name) or name.replace("_", " ").replace("-", " ").capitalize()


def picked():
    try:
        with open(CURRENT) as f:
            return f.read().strip() or "auto"
    except OSError:
        return "auto"


def own(data, name):
    """What the look `name` sets itself, over [default]."""
    if name in SPECIAL:
        return section(data, SPECIAL[name][1])
    return section(data, "looks", name) or ({"effect": name} if name in EFFECTS else {})


def layered(*layers):
    """Later layers win. Keys with their own colours belong to one look: the last layer's, not mixed with the ones below."""
    d = dict(BASE)
    for layer in layers:
        d.pop("keys", None)
        d.update(layer)
    return d


def merged(data, name):
    return layered(section(data, "default"), own(data, name))


def in_force(data, name="auto", battery=False, appid=None):
    """What the keyboard shows: [default], [battery], the picked look, then [game] and [games.ID]."""
    layers = [section(data, "default")]
    if battery and section(data, "battery"):
        layers.append({k: v for k, v in section(data, "battery").items() if v != ""})
    if name != "auto":
        layers.append(own(data, name))
    if appid is not None:
        layers += [s for s in (section(data, "game"), section(data, "games", str(appid))) if s]
    return layered(*layers)


def known(data, name):
    return name in cycle(data) or name in EFFECTS or name == "auto" or bool(section(data, "looks", name))


def pick(how):
    """next, prev or a look's name. Returns the new one."""
    data = load()
    if how in ("next", "prev"):
        looks, cur = cycle(data), picked()
        i = looks.index(cur) if cur in looks else 0
        how = looks[(i + (1 if how == "next" else -1)) % len(looks)]
    elif not known(data, how):
        raise ValueError(f"there's no look called {how}")
    replace(CURRENT, how + "\n")
    return how


def parse(pairs):
    """["color=ff0000", "speed=1.5"] -> checked settings"""
    out = {}
    for p in pairs:
        k, _, v = p.partition("=")
        if k == "effect" and v in EFFECTS or k == "reactive" and v in REACTIVE:
            out[k] = v
        elif k in ("color", "color2", "reactive_color") and re.fullmatch(r"#?[0-9a-fA-F]{6}", v):
            out[k] = "#" + v.lstrip("#").lower()
        elif k == "reactive_color" and v == "rainbow":
            out[k] = v
        elif k in LIMITS:
            try:
                n = float(v)
            except ValueError:
                n = -1.0
            if not LIMITS[k][0] <= n <= LIMITS[k][1]:
                raise ValueError(f"{k} goes from {LIMITS[k][0]:g} to {LIMITS[k][1]:g}")
            out[k] = n
        else:
            raise ValueError(f"not a setting of a look: {p}")
    return out


def color_keys(name, color, lights):
    """Give lights (by their two-digit names) a colour of their own in this look; "none" takes it away again."""
    if color != "none" and not re.fullmatch(r"#?[0-9a-fA-F]{6}", color):
        raise ValueError(f"not a color: {color}")
    if not lights or not all(re.fullmatch(r"[0-9a-f]{2}", l) for l in lights):
        raise ValueError("lights have two-digit names, such as 6d")
    edit(name, {}, lambda look: [look.setdefault("keys", {}).pop(l, None) if color == "none" else
                                 look.setdefault("keys", {}).update({l: "#" + color.lstrip("#").lower()}) for l in lights])


def edit(name, changes, more=None):
    data = load()
    if name not in SPECIAL and not known(data, name):
        raise ValueError(f"there's no look called {name}")
    whole = {k: v for k, v in merged(data, name).items() if k in BASE}
    where = data.setdefault(SPECIAL[name][1], {}) if name in SPECIAL else data.setdefault("looks", {}).setdefault(name, {})
    where.update({**whole, **changes})
    if more:
        more(where)
    if not where.get("keys"):
        where.pop("keys", None)
    save(data)


def create(title, like="auto"):
    data = load()
    name = "_".join(title.strip().lower().split())
    if not re.fullmatch(r"[a-z0-9_]{1,30}", name):
        raise ValueError("a name can have letters, numbers and spaces, up to 30")
    if known(data, name) or name in SPECIAL or name in ("next", "prev", "edit", "new", "delete"):
        raise ValueError("that name is taken")
    data.setdefault("looks", {})[name] = {k: v for k, v in merged(data, like).items() if k in BASE or k == "keys"}
    data.setdefault("cycle", {})["looks"] = cycle(data) + [name]
    save(data)
    return pick(name)


def delete(name):
    data = load()
    if name in SPECIAL or not known(data, name):
        raise ValueError(f"{label(name)} can't be deleted" if name in SPECIAL else f"there's no look called {name}")
    left = [x for x in cycle(data) if x != name]
    data.setdefault("cycle", {})["looks"] = left or ["auto"]
    section(data, "looks").pop(name, None)
    save(data)
    if picked() == name:
        pick("auto")


def overview():
    """For `computerctl status`: the looks with their settings, the picked one, and what keyboard-light says."""
    try:
        with open(STATE) as f:
            now = json.load(f)
    except (OSError, ValueError):
        now = {}
    out = {"current": picked(), "now": now, "looks": [], "error": ""}
    try:
        data = load()
    except (OSError, ValueError) as e:
        out["error"] = f"keyboard.toml has a mistake in it: {e}"
        return out
    names = cycle(data)
    if out["current"] not in names:
        names.append(out["current"])
    for n in names + ["battery", "game"]:
        look = {"keys": {}, **{k: v for k, v in merged(data, n).items() if k in BASE or k == "keys" and isinstance(v, dict)}}
        out["looks"].append({"key": n, "label": label(n), "own": n not in SPECIAL and n not in EFFECTS, **look})
    return out


def osd(text):
    """Plasma's bubble, like the one for the volume."""
    try:
        subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.plasmashell", "--object-path", "/org/kde/osdService",
                        "--method", "org.kde.osdService.showText", "input-keyboard", text], capture_output=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        pass
