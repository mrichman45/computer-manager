"""Settings from before 1.0.0: Computer Manager was called Laptop Control then, and Checkup was a program of its own.
home() moves what they kept in your home folder, once. The system's part (/etc, /var/lib) is moved by the package
(computer-manager.install)."""
import os

HOME = os.environ.get("COMPUTER_MANAGER_HOME", os.path.expanduser("~"))
LIB = os.environ.get("COMPUTER_MANAGER_LIB", "/usr/lib/computer-manager")
OLD_LIB = "/usr/lib/laptop-control"
NEW = "computer-manager"
FOLDERS = ((".config/laptop-control", f".config/{NEW}"), (".local/state/laptop-control", f".local/state/{NEW}"))
FILES = ((".config/checkup/config.json", f".config/{NEW}/setup.json"), (".config/checkup/extras.json", f".config/{NEW}/found.json"),
         (".local/state/checkup/state.json", f".local/state/{NEW}/setup.json"), (".local/share/checkup/guides", f".local/share/{NEW}/guides"))


def move(old, new):
    """Never replaces anything that's already there."""
    old, new = f"{HOME}/{old}", f"{HOME}/{new}"
    if not os.path.lexists(old):
        return
    if os.path.isdir(old) and not os.path.islink(old) and os.path.isdir(new):
        for name in os.listdir(old):
            move(os.path.relpath(f"{old}/{name}", HOME), os.path.relpath(f"{new}/{name}", HOME))
    elif not os.path.lexists(new):
        os.makedirs(os.path.dirname(new), exist_ok=True)
        os.rename(old, new)
    tidy(old)


def tidy(folder):
    try:
        os.rmdir(folder)                                 # only when it's empty
    except OSError:
        pass


def links():
    """~/.local/bin/gpu-run and the like, which Steam and Heroic call"""
    folder = f"{HOME}/.local/bin"
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        p = f"{folder}/{name}"
        if os.path.islink(p) and os.readlink(p).startswith(OLD_LIB + "/"):
            new = f"{folder}/.{name}.new"
            if os.path.lexists(new):
                os.unlink(new)
            os.symlink(LIB + os.readlink(p)[len(OLD_LIB):], new)
            os.replace(new, p)


def home():
    if os.geteuid() == 0 and "COMPUTER_MANAGER_HOME" not in os.environ:
        return                                           # sudo computerctl: not root's home, and never your files as root
    try:
        for old, new in FOLDERS + FILES:
            move(old, new)
        for folder in (".config/checkup", ".local/state/checkup", ".local/share/checkup"):
            tidy(f"{HOME}/{folder}")
        links()
    except OSError as e:
        print("couldn't move the settings of Laptop Control or Checkup:", e, flush=True)
