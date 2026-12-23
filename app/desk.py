"""The parts of the app that belong to your desktop, not the hardware: the built-in screen, updates and closing apps when a
game starts. Everything here runs as you."""
import json, os, re, shutil, subprocess, time

HOME = os.environ.get("LAPTOP_CONTROL_HOME", os.path.expanduser("~"))
CLOSE = f"{HOME}/.config/laptop-control/auto-close.json"
CLOSE_UNIT = "laptop-control-autoclose.service"
PACMAN_LOG = os.environ.get("LAPTOP_CONTROL_PACMAN_LOG", "/var/log/pacman.log")
VRR = ("never", "always", "automatic")                   # libkscreen's numbers for them
NEVER_CLOSE = re.compile(r"steam|laptop-control|kwin|plasmashell|plasma|polkit|kdeconnect|xdg|kaccess|ksmserver", re.I)


def run(*cmd, timeout=10, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


# ---------- the built-in screen ----------

def screen():
    """{"name", "hz", "rates": [..], "vrr": never/always/automatic or None (the screen can't)}"""
    r = run("kscreen-doctor", "-j")
    try:
        outs = json.loads(r.stdout)["outputs"]
    except (ValueError, KeyError, TypeError):
        raise ValueError("KDE's kscreen-doctor didn't answer (package kscreen)")
    out = next((o for o in outs if o.get("enabled") and str(o.get("name", "")).startswith(("eDP", "LVDS", "DSI"))), None)
    if not out:
        raise ValueError("the built-in screen is off")
    modes = out.get("modes", [])
    cur = next((m for m in modes if str(m.get("id")) == str(out.get("currentModeId"))), None)
    if not cur:
        raise ValueError("KDE didn't say what the screen is showing")
    rates = {round(m["refreshRate"]): str(m["id"]) for m in modes if m.get("size") == cur.get("size")}
    rates[round(cur["refreshRate"])] = str(cur["id"])
    vrr = out.get("vrrPolicy")
    size = cur.get("size", {})
    return {"name": out["name"], "hz": round(cur["refreshRate"]), "rates": sorted(rates), "ids": rates,
            "size": f"{size.get('width')} × {size.get('height')}", "vrr": VRR[vrr] if vrr in (0, 1, 2) else None}


def set_screen(what, value):
    s = screen()
    if what == "rate" and value.isdigit() and int(value) in s["ids"]:
        arg = f"output.{s['name']}.mode.{s['ids'][int(value)]}"
    elif what == "vrr" and value in VRR and s["vrr"]:
        arg = f"output.{s['name']}.vrrpolicy.{value}"
    else:
        raise ValueError("this screen doesn't offer that")
    r = run("kscreen-doctor", arg)
    if r.returncode:
        raise ValueError(r.stderr.strip() or "KDE refused it")


# ---------- updates ----------

def history(limit=5):
    """The last days packages were updated: [{"date", "count", "names"}], newest first."""
    days = {}
    try:
        with open(PACMAN_LOG, errors="replace") as f:
            for line in f:
                m = re.match(r"\[(\d{4}-\d\d-\d\d)T[^]]*\] \[ALPM\] upgraded (\S+)", line)
                if m:
                    days.setdefault(m[1], []).append(m[2])
    except OSError:
        pass
    return [{"date": d, "count": len(n), "names": n[:6]} for d, n in sorted(days.items(), reverse=True)[:limit]]


def updates():
    """Asks the package servers; doesn't change anything."""
    r = run("checkupdates", timeout=90)
    if r.returncode == 127:
        raise ValueError("checkupdates is missing (package pacman-contrib)")
    if r.returncode not in (0, 2):                       # 2 = nothing to update
        raise ValueError((r.stderr.strip().splitlines() or ["the package servers didn't answer"])[-1])
    out = []
    for line in r.stdout.splitlines():
        p = line.split()
        if len(p) == 4:
            out.append({"name": p[0], "old": p[1], "new": p[3]})
    return out


STATES = os.environ.get("XDG_STATE_HOME") or f"{HOME}/.local/state"
UPDATED = f"{STATES}/laptop-control/updated"             # when System Update last finished; the app waits for it
CACHY = f"{STATES}/arch-update"                          # Cachy-Update keeps the name of the program it comes from
WEEKLY = ("legion-session", "msi-session")               # their weekly reminder counts from the time in last-update
DISCOVER = ("/", "org.kde.discover.NotifyNotifier")      # what Discover tells KDE's update icon after an update


def cachy():
    return next((t for t in ("cachy-update", "arch-update") if shutil.which(t)), None)


def lines(path):
    try:
        with open(path) as f:
            return [x for x in f.read().splitlines() if x.strip()]
    except OSError:
        return None


def known():
    """What Cachy-Update found the last time it looked, without asking the servers: {"updates", "time"} or None"""
    if not cachy():
        return None
    parts = [lines(f"{CACHY}/last_updates_check_{p}") for p in ("packages", "aur", "flatpak")]
    when = lines(f"{CACHY}/last_updates_check_time")
    if parts[0] is None or not when or not when[0].isdigit():
        return None
    out = []
    for p in sum((p or [] for p in parts), []):
        w = p.split()
        out.append({"name": w[0], "old": w[1], "new": w[3]} if len(w) == 4 and w[2] == "->" else {"name": p, "old": "", "new": ""})
    return {"updates": out, "time": int(when[0])}


def finished():
    t = lines(UPDATED)
    return int(t[0]) if t and t[0].isdigit() else 0


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def tell_reminders(worked):
    """After an update: everything that reminds you of updates looks again. Returns what was told, in words."""
    told, now = [], int(time.time())
    try:
        left = len(updates())
    except ValueError:                                   # no network or no checkupdates: go by how the update ended
        left = 0 if worked else None
    if left == 0:
        for name in WEEKLY:
            if os.path.isdir(f"{STATES}/{name}"):
                write(f"{STATES}/{name}/last-update", f"{now}\n")
                told.append("the weekly reminder")
    tool = cachy()
    if tool:
        run(tool, "--check", timeout=180)                # sets its tray icon and list to what's really left
        note = lines(f"{os.environ.get('XDG_RUNTIME_DIR', '')}/arch-update/notif_param")
        if not lines(f"{CACHY}/last_updates_check") and note and note[0].isdigit():
            run("gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
                "--method", "org.freedesktop.Notifications.CloseNotification", note[0])
        told.append("Cachy-Update")
    if shutil.which("plasma-discover"):                  # KDE's update icon listens for this; Discover sends it too
        run("gdbus", "emit", "--session", "--object-path", DISCOVER[0], "--signal", DISCOVER[1])
        told.append("KDE's update icon")
    write(UPDATED, f"{now}\n")
    return {"told": told, "left": left}


def launch(*cmd):
    if not shutil.which(cmd[0]):
        raise ValueError(f"{cmd[0]} isn't installed")
    r = run("systemd-run", "--user", "--collect", "--quiet", "--", *cmd)
    if r.returncode:
        raise ValueError(r.stderr.strip() or f"{cmd[0]} didn't start")


def update_terminal():
    """Cachy-Update itself if it's installed (what its notification starts too), else paru, yay or pacman."""
    tool = next((t for t in ("paru", "yay") if shutil.which(t)), None)
    cmd = cachy() or (f"{tool} -Syu" if tool else "sudo pacman -Syu")
    if not shutil.which("konsole"):
        raise ValueError(f"Konsole isn't installed; in a terminal: {cmd}")
    launch("konsole", "-e", "bash", "-c", f'{cmd}; laptopctl updated $?; echo; read -rp "Press Enter to close."')


# ---------- close apps when a game starts ----------

def app_name(unit):
    """app-org.mozilla.firefox@1f2e.service, app-org.kde.kate-4242.scope, app-discord@autostart.service -> the app's name"""
    m = re.fullmatch(r"app-(.+?)(?:@[^@]*|-\d+)?\.(?:service|scope)", unit)
    if not m:
        return None
    name = re.sub(r"\\x([0-9a-f]{2})", lambda h: chr(int(h[1], 16)), m[1])
    return name if not NEVER_CLOSE.search(name) else None


def running_apps():
    """{name: [its systemd units]}: KDE starts every app in one of its own."""
    r = run("systemctl", "--user", "list-units", "app-*", "--state=active", "--plain", "--no-legend", "--full")
    apps = {}
    for line in r.stdout.splitlines():
        unit = (line.split() or [""])[0]
        name = app_name(unit)
        if name:
            apps.setdefault(name, []).append(unit)
    return apps


def close_list():
    try:
        with open(CLOSE) as f:
            return [str(a) for a in json.load(f)["apps"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def set_close_list(apps):
    os.makedirs(os.path.dirname(CLOSE), exist_ok=True)
    with open(CLOSE + ".new", "w") as f:
        json.dump({"apps": sorted(set(apps))}, f)
    os.replace(CLOSE + ".new", CLOSE)


def pretty(name):
    last = name.rsplit(".", 1)[-1] if "." in name else name
    return last.replace("-", " ").replace("_", " ").capitalize()


def close_overview():
    chosen, now = close_list(), running_apps()
    return [{"key": n, "label": pretty(n), "on": n in chosen, "running": n in now} for n in sorted(set(chosen) | set(now), key=lambda n: pretty(n).lower())]


def close_apps():
    """Ask the chosen apps to close, as when you log out. Returns the names."""
    now, chosen = running_apps(), close_list()
    closed = [n for n in chosen if n in now]
    units = [u for n in closed for u in now[n]]
    if units:
        run("systemctl", "--user", "stop", "--no-block", *units)
    return closed
