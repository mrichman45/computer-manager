"""For `computerctl transfer`: what's in an old copy of a script that the packaged one doesn't have.

The settings are the NAME=value lines at the top of a script, down to the line that reads its settings file (it
mentions computer-manager/NAME.conf). Different values are kept in that file; different code means: leave it alone."""
import difflib, re, shlex

SETTING = re.compile(r"([A-Z][A-Z0-9_]*)=(.*)$")
CONF_LINE = re.compile(r"(computer-manager|laptop-control)/legion-.*\.conf")
PATHS = ("LEGION_POWER",)                                # moved with the scripts, not a setting


def value(text):
    try:
        return " ".join(shlex.split(text, comments=True))
    except ValueError:
        return text.strip()


def settings(text):
    """{name: the whole right side} of the lines above the one that reads the settings file"""
    out = {}
    for line in text.splitlines():
        if CONF_LINE.search(line):
            return out
        m = SETTING.match(line)
        if m:
            out[m[1]] = m[2]
    return out


def code(text, names):
    lines = []
    for line in text.splitlines():
        m = SETTING.match(line)
        if not line.strip() or line.lstrip().startswith("#") or (m and (m[1] in names or m[1] in PATHS)):
            continue
        if "_DMI" in line or CONF_LINE.search(line):
            continue                                     # lines only the packaged one has
        lines.append(line.rstrip())
    return lines


def compare(old, new):
    """(settings file text for what the old copy sets differently, diff of the code or "")"""
    now = settings(new)
    was = {m[1]: m[2] for m in map(SETTING.match, old.splitlines()) if m and m[1] in now}
    kept = [f"{k}={v}" for k, v in was.items() if value(v) != value(now[k])]
    a, b = code(old, now), code(new, now)
    diff = "\n".join(difflib.unified_diff(a, b, "on this laptop", "in Computer Manager", lineterm="")) if a != b else ""
    return "\n".join(kept), diff


def with_kept(existing, kept):
    """The settings file after a move: what's already in it wins."""
    have = {m[1] for m in map(SETTING.match, existing.splitlines()) if m}
    new = [l for l in kept.splitlines() if SETTING.match(l)[1] not in have]
    head = existing or "# Your settings, read after the script's own. Same names as at the top of the script.\n"
    return head.rstrip("\n") + "\n" + "".join(l + "\n" for l in new)
