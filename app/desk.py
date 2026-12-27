"""The parts of the app that belong to your desktop, not the hardware: the built-in screen, updates and closing apps when a
game starts. Everything here runs as you."""
import json, os, re, shlex, shutil, subprocess, time

HOME = os.environ.get("COMPUTER_MANAGER_HOME", os.path.expanduser("~"))
CLOSE = f"{HOME}/.config/computer-manager/auto-close.json"
PACMAN_LOG = os.environ.get("COMPUTER_MANAGER_PACMAN_LOG", "/var/log/pacman.log")
VRR = ("never", "always", "automatic")                   # libkscreen's numbers for them
NEVER_CLOSE = re.compile(r"steam|computer-manager|kwin|plasmashell|plasma|polkit|kdeconnect|xdg|kaccess|ksmserver", re.I)


def run(*cmd, timeout=10, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


# ---------- notifications (instead of notify-send and kdialog) ----------

NOTES = ("--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications")


def gv(text):
    """A string in GVariant's text form, as gdbus reads its arguments"""
    return "'" + str(text).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"


def notify(app, icon, title, body="", ms=-1, actions=(), urgency=1):
    """A notification through KDE's notification service; returns its number, or None when nothing showed it"""
    acts = "[" + ", ".join(gv(a) for a in actions) + "]" if actions else "@as []"
    r = run("gdbus", "call", *NOTES, "--method", "org.freedesktop.Notifications.Notify", gv(app), "uint32 0", gv(icon), gv(title), gv(body),
            acts, "{'urgency': <byte %d>}" % urgency, f"int32 {int(ms)}")
    m = re.search(r"uint32 (\d+)", r.stdout)
    return int(m[1]) if r.returncode == 0 and m else None


def ask(app, icon, title, text, yes, no, cancel=None):
    """A question as a notification with buttons, like kdialog --yesnocancel: 0 = yes, 1 = no (or it went away
    unanswered), 2 = cancel or closed, 3 = nothing could show it. Waits for the answer."""
    try:
        mon = subprocess.Popen(["gdbus", "monitor", *NOTES], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except OSError:
        return 3
    try:
        time.sleep(0.3)                                  # listening before it shows, so no answer is missed
        acts = ["yes", yes, "no", no] + (["cancel", cancel] if cancel else [])
        nid = notify(app, icon, title, text, ms=0, actions=acts, urgency=2)    # 2 stays on the screen until answered
        if nid is None:
            return 3
        for line in mon.stdout:
            m = re.search(r"\.(ActionInvoked|NotificationClosed) \(uint32 (\d+), (?:'([^']*)'|uint32 (\d+))\)", line)
            if not m or int(m[2]) != nid:
                continue
            if m[1] == "ActionInvoked":
                return {"yes": 0, "no": 1, "cancel": 2}.get(m[3], 1)
            return 1 if m[4] == "1" else 2               # 1 = it expired; otherwise closed, which kdialog took as Cancel
        return 3
    finally:
        mon.terminate()
        try:
            mon.wait(timeout=3)
        except subprocess.TimeoutExpired:
            mon.kill()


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
    from checkup import pacdb                            # checkupdates, built in
    rc, text, err = pacdb.checkupdates()
    if rc not in (0, 2):                                 # 2 = nothing to update
        raise ValueError(err or "the package servers didn't answer")
    out = []
    for line in text.splitlines():
        p = line.split()
        if len(p) == 4:
            out.append({"name": p[0], "old": p[1], "new": p[3]})
    return out


STATES = os.environ.get("XDG_STATE_HOME") or f"{HOME}/.local/state"
UPDATED = f"{STATES}/computer-manager/updated"             # when System Update last finished; the app waits for it
CACHY = f"{STATES}/arch-update"                          # Cachy-Update keeps the name of the program it comes from
WEEKLY = ("legion-session", "msi-session")               # their weekly reminder counts from the time in last-update
DISCOVER = ("/", "org.kde.discover.NotifyNotifier")      # what Discover tells KDE's update icon after an update


HELPERS = ("paru", "yay", "pikaur")                      # these install from the AUR too
# every updater this knows: (command, name). None is needed; pacman is always there.
UPDATERS = (("cachy-update", "Cachy-Update"), ("arch-update", "Arch-Update"), *((h, h) for h in HELPERS),
            ("plasma-discover", "Discover"), ("octopi", "Octopi"), ("pamac-manager", "Pamac"), ("flatpak", "Flatpak"))


def first(*tools):
    return next((t for t in tools if shutil.which(t)), None)


def cachy():
    return first("cachy-update", "arch-update")


def updaters():
    """The names of the updaters on this laptop, the ones that install from Computer Manager first"""
    found = [name for tool, name in UPDATERS if shutil.which(tool)]
    if "Cachy-Update" in found and "Arch-Update" in found:      # one package, two commands
        found.remove("Arch-Update")
    return found + ["pacman"]


def waiting():
    """Updates from every source the updaters here can install: the repos, the AUR and Flatpak"""
    out, helper = updates(), first(*HELPERS)
    if helper:
        for line in run(helper, "-Qua", timeout=60).stdout.splitlines():
            p = line.split()
            if len(p) == 4 and p[2] == "->":
                out.append({"name": p[0], "old": p[1], "new": p[3]})
    if shutil.which("flatpak"):
        apps = run("flatpak", "remote-ls", "--updates", "--columns=application", timeout=60).stdout.split()
        out += [{"name": a, "old": "", "new": ""} for a in sorted(set(apps)) if "." in a]
    return out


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
    except ValueError:                                   # no network: go by how the update ended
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
        told.append(dict(UPDATERS)[tool])
    if shutil.which("plasma-discover"):                  # KDE's update icon listens for this; Discover sends it too
        run("gdbus", "emit", "--session", "--object-path", DISCOVER[0], "--signal", DISCOVER[1])
        told.append("KDE's update icon")
    if shutil.which("octopi-notifier"):                  # watches pacman's database itself, so it already knows
        told.append("Octopi")
    write(UPDATED, f"{now}\n")
    return {"told": told, "left": left}


# ---------- Computer Manager itself, and firmware ----------

# where makepkg -si is run; the folder may still have its old name
SOURCE = next((d for d in (f"{HOME}/.local/src/computer-manager", f"{HOME}/.local/src/laptop-control") if os.path.isdir(f"{d}/.git")), f"{HOME}/.local/src/computer-manager")
VERSION_FILE = os.environ.get("COMPUTER_MANAGER_LIB", "/usr/lib/computer-manager") + "/VERSION"


def git(*a, timeout=30):
    return run("git", "-C", SOURCE, *a, timeout=timeout, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "SSH_ASKPASS": ""})


def number_of(version):
    return [int(x) for x in re.findall(r"\d+", version or "")]


def self_check():
    """Computer Manager's own newest version on GitHub: {"installed", "latest", "available", "changes"}"""
    installed = (lines(VERSION_FILE) or [""])[0]
    if not os.path.isdir(f"{SOURCE}/.git"):
        raise ValueError(f"the copy Computer Manager was installed from isn't in {SOURCE}")
    r = git("fetch", "--quiet", "origin", "main")
    if r.returncode:
        raise ValueError("GitHub: " + (r.stderr.strip().splitlines() or ["no answer"])[-1])
    m = re.search(r"^pkgver=(\S+)", git("show", "origin/main:PKGBUILD").stdout, re.M)
    latest = m[1] if m else ""
    new = number_of(latest) > number_of(installed)
    return {"installed": installed, "latest": latest, "available": new,
            "changes": git("log", "--format=%s", "-n", "15", "HEAD..origin/main").stdout.splitlines() if new else []}


def terminal():
    """The terminal program to open a window with (the Legion has Alacritty instead of Konsole)"""
    found = next((t for t in ("konsole", "alacritty", "kitty", "foot", "xterm") if shutil.which(t)), None)
    if not found:
        raise ValueError("no terminal program is installed (Konsole, Alacritty, kitty, foot or xterm)")
    return found


def self_update(here=False):
    """checkup/pull.py instead of `git pull`: the guides this computer wrote in don't stand in the way. here = in this terminal"""
    lib = shlex.quote(os.path.dirname(os.path.realpath(__file__)))
    cmd = (f'cd {shlex.quote(SOURCE)} && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={lib} python3 -m checkup.pull {shlex.quote(SOURCE)} && makepkg -si '
           '&& echo && echo "Done. Close and reopen Computer Manager."')
    if here:
        return subprocess.run(["bash", "-c", cmd]).returncode
    launch(terminal(), "-e", "bash", "-c", cmd + '; read -rp "Press Enter to close."')


def firmware():
    """What fwupd offers for this laptop and its drives. Only looks; installing is `fwupdmgr update`."""
    if not shutil.which("fwupdmgr"):
        raise ValueError("fwupd isn't installed; in a terminal: sudo pacman -S fwupd")
    run("fwupdmgr", "refresh", "--assume-yes", timeout=90)                # fails when it did this a moment ago, which is fine
    r = run("fwupdmgr", "get-updates", "--json", timeout=90)
    try:
        devices = json.loads(r.stdout or "{}").get("Devices", [])
    except ValueError:
        devices = []
    if r.returncode not in (0, 2):                       # 2 = nothing to do
        raise ValueError((r.stderr.strip().splitlines() or ["fwupd didn't answer"])[-1])
    out = []
    for d in devices:
        if d.get("Releases"):
            new = d["Releases"][0]
            out.append({"name": d.get("Name", "?"), "old": d.get("Version", ""), "new": new.get("Version", ""), "about": new.get("Summary", "")})
    return out


def new_configs():
    """Settings files an update brought but didn't put in place, because yours was changed"""
    out = []
    for folder, _, files in os.walk(f"{ETC}"):           # folders only root can read are skipped
        out += [f"{folder}/{f}" for f in files if f.endswith(".pacnew")]
    return sorted(out)


# What an update leaves behind. The same things Cachy-Update asks about at the end, found the same way and with its settings.

CACHE = os.environ.get("COMPUTER_MANAGER_CACHE", "/var/cache/pacman/pkg")
MODULES = "/usr/lib/modules"
ETC = "/etc"


def keep():
    """How many versions Cachy-Update keeps: (of installed packages, of removed ones)"""
    conf = "\n".join(lines(f"{os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config'}/arch-update/arch-update.conf") or [])
    def number(key, usual):
        m = re.search(rf"^\s*{key}\s*=\s*(\d+)\s*$", conf, re.M)
        return int(m[1]) if m else usual
    return number("KeepOldPackages", 3), number("KeepUninstalledPackages", 0)


def old_files():
    """What paccache -rk OLD and -ruk GONE would remove (built in, so pacman-contrib isn't needed)"""
    from checkup import pacdb
    old, gone = keep()
    return pacdb.old_packages(old, gone, cache=CACHE)


def orphans():
    """Packages that came along with others and that nothing needs now, with what goes when they go"""
    top = run("pacman", "-Qtdq").stdout.split()
    if not top:
        return []
    r = run("pacman", "-Rsp", "--print-format", "%n", *top)
    return sorted(set(top) | set(r.stdout.split() if r.returncode == 0 else []))


def unused_flatpaks():
    if not shutil.which("flatpak"):
        return []
    return re.findall(r"^\s*\d+\.\s+(\S+)", run("flatpak", "uninstall", "--unused", timeout=30, input="n\n").stdout, re.M)


def size(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{max(n / 1e6, 0.1):.0f} MB" if n >= 1e6 else "less than 1 MB"


def leftovers():
    """[{"key", "ask", "about", "yes", "names"}]: the questions System Update asks after an update. Only looks."""
    out = []
    if not os.path.exists(f"{MODULES}/{os.uname().release}/vmlinuz"):
        out.append(dict(key="restart", ask="Restart now?", yes="Restart", names=[],
                        about="The kernel was updated. Until you restart, things you plug in may not work."))
    files = old_files()
    if files:
        room = 0
        for f in files:
            try:
                room += os.path.getsize(f"{CACHE}/{f}")
            except OSError:
                pass
        n, (old, gone) = len(files), keep()
        kept = f"The newest {old} versions of what's installed stay" if old > 1 else "The newest version of what's installed stays" if old else "No older versions stay"
        out.append(dict(key="cache", ask="Remove old versions of packages?", yes="Remove them", names=[],
                        about=f"{n} saved package file{'s' if n > 1 else ''}, {size(room)}. {kept}, in case you need to go back."
                        if old else f"{n} saved package file{'s' if n > 1 else ''}, {size(room)}. {kept}."))
    names = orphans()
    if names:
        out.append(dict(key="orphans", ask="Remove packages nothing needs anymore?", yes="Remove them", names=names,
                        about="They came along with other packages. Keep them if you use one of them yourself: " + ", ".join(names)))
    names = unused_flatpaks()
    if names:
        out.append(dict(key="flatpak", ask="Remove Flatpak parts no app uses?", yes="Remove them", names=names, about=", ".join(names)))
    names = new_configs()
    if names:                                            # no button: a wrong merge can stop the system from starting
        out.append(dict(key="pacnew", ask="Compare new settings files", yes="", names=names,
                        about="An update brought a new version of settings you changed, and kept yours. Compare them with: sudo pacdiff\n" + "\n".join(names)))
    return out


def as_root(*cmd):
    r = run("pkexec", *cmd, timeout=900)                 # KDE asks for the password
    if r.returncode == 126:
        raise ValueError("Nothing was removed: the password was cancelled.")
    if r.returncode:
        raise ValueError((r.stderr.strip().splitlines() or ["it didn't work"])[-1])


def clean(what, names):
    """Yes to one of the questions. Packages are only removed if they're exactly the ones that were shown."""
    if what == "cache":
        files = [os.path.join(CACHE, f) for f in old_files()]
        files += [f + ".sig" for f in files if os.path.exists(f + ".sig")]
        if files:      # only names from pacman's cache folder, worked out just now
            as_root("/usr/bin/rm", "-f", "--", *files)
    elif what == "orphans":
        if not names or sorted(names) != orphans():
            raise ValueError("The list has changed since it was shown. Look at it again first.")
        as_root("pacman", "-Rns", "--noconfirm", "--", *names)
    elif what == "flatpak":
        r = run("flatpak", "uninstall", "--unused", "-y", timeout=600)
        if r.returncode:
            raise ValueError((r.stderr.strip().splitlines() or ["Flatpak didn't remove them"])[-1])
    elif what == "restart":                              # KDE's own dialog, so open work can still be saved
        r = run("gdbus", "call", "--session", "--dest", "org.kde.LogoutPrompt", "--object-path", "/LogoutPrompt", "--method", "org.kde.LogoutPrompt.promptReboot")
        if r.returncode:
            raise ValueError("KDE's restart dialog didn't open. Restart from the application menu.")
    else:
        raise ValueError("clean cache, orphans, flatpak or restart")


def launch(*cmd, after=None):
    """Start a program of its own; `after` is a command for when it has closed."""
    if not shutil.which(cmd[0]):
        raise ValueError(f"{cmd[0]} isn't installed")
    r = run("systemd-run", "--user", "--collect", "--quiet", *([f"--property=ExecStopPost={after}"] if after else []), "--", *cmd)
    if r.returncode:
        raise ValueError(r.stderr.strip() or f"{cmd[0]} didn't start")


def update_command():
    """(name, command) of the updater to install with: the most complete one that's here. pacman always is."""
    tool = cachy()
    if tool:
        return dict(UPDATERS)[tool], tool
    helper = first(*HELPERS)
    return helper or "pacman", (f"{helper} -Syu" if helper else "sudo pacman -Syu") + (" && flatpak update" if shutil.which("flatpak") else "")


def update_terminal():
    """Cachy-Update ends with questions, and the window is often closed there: the reminders are told then too, going by what's
    really left."""
    cmd = update_command()[1]
    launch(terminal(), "-e", "bash", "-c", f'{cmd}; computerctl updated $?; echo; read -rp "Press Enter to close."', after="computerctl updated 1")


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
