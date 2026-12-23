"""Is a Steam game running? Shared by keyboard-light, macro-keys and auto-close."""
import glob, re


def steam_game():
    """The AppID of a running Steam game: Steam starts each one through a process with AppId=N."""
    for c in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            with open(c, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if b"AppId=" in raw and (b"SteamLaunch" in raw or b"reaper" in raw):
            m = re.search(rb"AppId=(\d+)", raw)
            if m and int(m[1]):
                return int(m[1])
    return None
