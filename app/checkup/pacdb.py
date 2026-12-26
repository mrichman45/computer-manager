"""pacman-contrib's checkupdates and paccache, built in.

checkupdates(): fetches each repository's package list into a folder of our own (never pacman's, so nothing is
half-synced) and asks pacman what's newer there. No root and no fakeroot: pacman only reads that folder.
old_packages(): the saved package files `paccache -k KEEP` and `paccache -uk GONE` would remove, with pacman's
own way of comparing versions.
"""

import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from email.utils import formatdate
from pathlib import Path

TMP = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
CACHE = os.environ.get("COMPUTER_MANAGER_CACHE", "/var/cache/pacman/pkg")
PKG = re.compile(r"^(?P<name>.+)-(?P<ver>[^-]+-[^-]+)-(?P<arch>[^-]+)\.pkg\.tar(\.\w+)?$")


def _run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", f"{cmd[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"


def _conf(*args):
    rc, out, _ = _run(["pacman-conf", *args], timeout=20)
    return out.split("\n") if rc == 0 else []


def _fetch(urls, dest, timeout):
    """The first server that has it wins; a file we already have is only fetched again when it changed."""
    for url in urls:
        req = urllib.request.Request(url, headers={"User-Agent": "Computer Manager (pacman-like)"})
        if dest.exists():
            req.add_header("If-Modified-Since", formatdate(dest.stat().st_mtime, usegmt=True))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                part = dest.with_suffix(dest.suffix + ".part")
                with open(part, "wb") as f:
                    shutil.copyfileobj(r, f)
                stamp = r.headers.get("Last-Modified")
                part.replace(dest)
                if stamp:
                    from email.utils import parsedate_to_datetime
                    t = parsedate_to_datetime(stamp).timestamp()
                    os.utime(dest, (t, t))
                return True
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return True
        except (OSError, ValueError):
            pass
    return False


def checkupdates(timeout=20):
    """(returncode, "name old -> new" lines, error) like checkupdates: 0 = updates, 2 = none, 1 = couldn't check"""
    repos = [r for r in _conf("--repo-list") if r]
    if not repos:
        return 1, "", "pacman-conf didn't list any repositories"
    dbpath = (_conf("DBPath") or ["/var/lib/pacman/"])[0] or "/var/lib/pacman/"
    db = TMP / f"computer-manager-db-{os.getuid()}"
    (db / "sync").mkdir(parents=True, exist_ok=True)
    local = db / "local"
    if not local.is_symlink():
        if local.exists():
            shutil.rmtree(local)
        local.symlink_to(Path(dbpath) / "local")

    def one(repo):
        servers = [s for s in _conf(f"--repo={repo}", "Server") if s]
        got = _fetch([f"{s.rstrip('/')}/{repo}.db" for s in servers], db / "sync" / f"{repo}.db", timeout)
        if got:   # a signature, where the repository has one (most don't sign their lists)
            _fetch([f"{s.rstrip('/')}/{repo}.db.sig" for s in servers], db / "sync" / f"{repo}.db.sig", timeout)
        return repo, got

    with ThreadPoolExecutor(max_workers=6) as pool:
        missing = [r for r, ok in pool.map(one, repos) if not ok]
    if missing:
        return 1, "", "the package servers didn't answer for " + ", ".join(missing)
    rc, out, err = _run(["pacman", "-Qu", "--dbpath", str(db), "--logfile", "/dev/null"], timeout=60)
    lines = [l for l in out.splitlines() if l.strip()]          # held-back ones too, marked [ignored], like checkupdates
    if rc not in (0, 1):
        return 1, "", (err.strip().splitlines() or ["pacman couldn't read the package lists"])[-1]
    return (0 if lines else 2), "\n".join(lines) + ("\n" if lines else ""), ""


# ---------------------------------------------------------------- versions, as pacman compares them (alpm_pkg_vercmp)

def _rpmvercmp(a, b):
    """libalpm's rpmvercmp, step by step"""
    if a == b:
        return 0
    alnum = lambda c: c.isascii() and c.isalnum()
    digit = lambda c: c.isascii() and c.isdigit()
    alpha = lambda c: c.isascii() and c.isalpha()
    one = two = p1 = p2 = 0
    while one < len(a) and two < len(b):
        while one < len(a) and not alnum(a[one]):
            one += 1
        while two < len(b) and not alnum(b[two]):
            two += 1
        if not (one < len(a) and two < len(b)):
            break
        if one - p1 != two - p2:                         # separators of different lengths
            return -1 if one - p1 < two - p2 else 1
        p1, p2 = one, two
        isnum = digit(a[p1])
        kind = digit if isnum else alpha
        while p1 < len(a) and kind(a[p1]):
            p1 += 1
        while p2 < len(b) and kind(b[p2]):
            p2 += 1
        if p2 == two:                                    # a number against letters: the number is newer
            return 1 if isnum else -1
        x, y = a[one:p1], b[two:p2]
        if isnum:
            x, y = x.lstrip("0"), y.lstrip("0")
            if len(x) != len(y):
                return 1 if len(x) > len(y) else -1
        if x != y:
            return 1 if x > y else -1
        one, two = p1, p2
    rest_a, rest_b = a[one:], b[two:]
    if not rest_a and not rest_b:
        return 0
    # letters left over never beat an end: 1.0a < 1.0 < 1.0.1
    if (not rest_a and not alpha(rest_b[:1] or "0")) or alpha(rest_a[:1] or "0"):
        return -1
    return 1


def _split(v):
    m = re.match(r"^(\d*):", v)
    epoch, rest = (m[1] or "0", v[m.end():]) if m else ("0", v)
    ver, _, rel = rest.rpartition("-") if "-" in rest else (rest, "", "")
    return epoch, ver, rel


def vercmp(a, b):
    """-1, 0 or 1, like pacman's vercmp"""
    if a == b:
        return 0
    ea, va, ra = _split(a)
    eb, vb, rb = _split(b)
    r = _rpmvercmp(ea, eb) or _rpmvercmp(va, vb)
    if r == 0 and ra and rb:
        r = _rpmvercmp(ra, rb)
    return r


def old_packages(keep, keep_gone, installed=None, cache=None):
    """Files in pacman's cache that `paccache -rk KEEP` and `paccache -ruk KEEP_GONE` remove (their .sig files go with them)"""
    from functools import cmp_to_key
    cache = cache or CACHE
    if installed is None:
        rc, out, _ = _run(["pacman", "-Qq"], timeout=30)
        installed = set(out.split()) if rc == 0 else None
    if installed is None:
        return []
    groups = {}
    try:
        names = os.listdir(cache)
    except OSError:
        return []
    for f in names:
        m = PKG.match(f)
        if m and not f.endswith(".sig") and os.path.isfile(os.path.join(cache, f)):
            groups.setdefault((m["name"], m["arch"]), []).append((m["ver"], f))
    out = []
    for (name, _), files in groups.items():
        n = keep if name in installed else min(keep, keep_gone)
        files.sort(key=cmp_to_key(lambda x, y: vercmp(x[0], y[0])), reverse=True)
        out += [f for _, f in files[n:]]
    return sorted(out)
