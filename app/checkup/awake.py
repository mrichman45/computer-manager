"""Keep the computer awake and unlocked while a stability test runs.

Each program here holds its lock for as long as `cat` runs, and `cat` ends when the pipe from this program closes. So a crashed
or killed Computer Manager can't leave sleep blocked.
"""

import subprocess

from .util import which

APP = "Computer Manager"
REASON = "Stability test running"
HOLDERS = (
    ("systemd-inhibit", ["--what=sleep:idle", f"--who={APP}", f"--why={REASON}", "--mode=block", "cat"]),   # sleep
    ("kde-inhibit", ["--power", "--screenSaver", "cat"]),                                   # Plasma: blanking and locking
    ("cinnamon-session-inhibit", ["--inhibit", "idle", "--reason", REASON, "cat"]),
)


class KeepAwake:
    def __init__(self):
        self._procs = []

    @property
    def active(self):
        return any(p.poll() is None for p in self._procs)

    def start(self):
        if not self._procs:
            for name, args in HOLDERS:
                if which(name):
                    try:
                        self._procs.append(subprocess.Popen([name, *args], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                                            stderr=subprocess.DEVNULL))
                    except OSError:
                        pass
        return self.active

    def stop(self):
        for p in self._procs:
            try:
                p.stdin.close()
                p.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()
                p.wait()
        self._procs = []
