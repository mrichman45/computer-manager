"""Bring the newest version from GitHub into the clone, keeping what Computer Manager wrote there.

Every check can write to the guide and machines.json inside the clone, and a plain `git pull` then refuses, or conflicts when both
sides changed. These two are put together by what they mean instead: fix-log entries one by one, found apps as lists, names as names.
Any other changed file is merged line by line. Where that isn't possible GitHub's version wins, and this says so.

Before anything changes, everything as it was goes into a git reference (BACKUP): `git show refs/computer-manager/before-update:FILE`.
Afterwards the clone is GitHub's main plus this computer's changes, not committed. Run with: python3 -m checkup.pull FOLDER
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from . import discover
from .guide import MARKER

BACKUP = "refs/computer-manager/before-update"
GONE = object()


class Stopped(Exception):
    pass


def merge_json(base, mine, theirs):
    """GitHub's version plus what changed here since `base`. The same value changed on both sides: this computer's."""
    if mine == base or mine == theirs:
        return theirs
    if theirs == base:
        return mine
    if isinstance(mine, dict) and isinstance(theirs, dict):
        base = base if isinstance(base, dict) else {}
        out = {}
        for k in [*theirs, *(k for k in mine if k not in theirs)]:
            v = merge_json(base.get(k, GONE), mine.get(k, GONE), theirs.get(k, GONE))
            if v is not GONE:
                out[k] = v
        return out
    if isinstance(mine, list) and isinstance(theirs, list):
        base = base if isinstance(base, list) else []
        return [v for v in theirs if v in mine or v not in base] + [v for v in mine if v not in base and v not in theirs]
    return theirs if mine is GONE else mine


def merge_machines(base, mine, theirs):
    base, mine, theirs = (json.loads(t or "{}") for t in (base, mine, theirs))
    data = merge_json(base, mine, theirs)
    for name, m in data.items():                  # what an older version recorded here by mistake stays out
        known = (theirs.get(name) or {}).get("extras") or {} if isinstance(m, dict) else {}
        extras = m.get("extras") if isinstance(m, dict) else None
        for key, wrong in (("remove", discover.LIBRARY.search), ("services", discover.KNOWN_SERVICES.__contains__)):
            if extras and key in extras:
                extras[key] = [v for v in extras[key] if v in known.get(key, []) or not wrong(v)]
                if not extras[key]:
                    del extras[key]
    return json.dumps(data, indent=2) + "\n"


def _parts(text):
    """A guide -> (the written part, fix-log entries). The list of found things is left out: it's made from machines.json."""
    text = re.sub(re.escape(discover.START) + r".*?" + re.escape(discover.END) + r"\n*", "", text, flags=re.S)
    text = re.sub(r"^---\n(\s*---\n)+", "---\n", text, flags=re.M)      # the line that came with it
    head, mark, log = text.partition(MARKER)
    return head.rstrip() + "\n", [e.strip() for e in re.split(r"^(?=### )", log, flags=re.M) if e.startswith("### ")], bool(mark)


def merge_guide(base, mine, theirs):
    """Returns (text, whether the written part fitted together). The found list is still GitHub's; the caller renews it."""
    (b, _, _), (m, entries, _), (t, known, marked) = map(_parts, (base, mine, theirs))
    whole, fits = theirs, True
    if m != b and m != t:
        words, fits = merge_lines(b, m, t)
        if fits:                                  # found list and log come back the way GitHub has them
            whole = words + ("\n" + MARKER + theirs.partition(MARKER)[2] if marked else "")
    old = set(_parts(base)[1])
    new = [e for e in entries if e not in known and e not in old]
    if new:
        if MARKER not in whole:
            whole = whole.rstrip() + f"\n\n## Fix log\n\n{MARKER}\n"
        whole = whole.replace(MARKER, MARKER + "\n\n" + "\n\n".join(new), 1)
    return whole, fits


def merge_lines(base, mine, theirs):
    """git's own three-way merge; (text, whether it fitted)"""
    with tempfile.TemporaryDirectory() as t:
        names = []
        for n, text in (("mine", mine), ("base", base), ("theirs", theirs)):
            Path(t, n).write_text(text)
            names.append(str(Path(t, n)))
        r = subprocess.run(["git", "merge-file", "-p", *names], capture_output=True, text=True)
    return (r.stdout, True) if r.returncode == 0 else (theirs, False)


def pull(repo, say=print):
    repo = Path(repo)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C.UTF-8"}

    def git(*a, ok=False):
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, env=env, errors="replace")
        if r.returncode and not ok:
            raise Stopped(f"git {a[0]}: " + (r.stderr.strip() or r.stdout.strip() or "it failed"))
        return r

    if (repo / ".git/rebase-merge").exists() or (repo / ".git/rebase-apply").exists() or (repo / ".git/MERGE_HEAD").exists():
        raise Stopped(f"an earlier merge was left unfinished in {repo}. Undo it with: git rebase --abort (or git merge --abort)")
    git("fetch", "--quiet", "origin", "main:refs/remotes/origin/main")
    if git("branch", "--show-current").stdout.strip() != "main":
        git("switch", "main")
    base = git("merge-base", "HEAD", "origin/main").stdout.strip()
    new = "origin/main"
    changed = [f for f in git("diff", "--name-only", "-z", base).stdout.split("\0") if f]
    kept = git("stash", "create", "Computer Manager, before an update", ok=True).stdout.strip() or git("rev-parse", "HEAD").stdout.strip()
    git("update-ref", BACKUP, kept)

    def at(rev, f):
        r = git("show", f"{rev}:{f}", ok=True)
        return r.stdout if r.returncode == 0 else None

    out, lost, guides = {}, [], set()
    for f in changed:
        here = repo / f
        b, t = at(base, f), at(new, f)
        try:
            m = here.read_text() if here.is_file() else None
        except UnicodeDecodeError:
            lost += [f] if t != b else []
            if t == b:
                out[f] = here.read_bytes()
            continue
        if m == t:
            continue
        if t == b:
            out[f] = m
        elif m is None or t is None:
            lost.append(f)
        elif f == "machines.json":
            try:
                out[f] = merge_machines(b, m, t)
            except ValueError:
                lost.append(f)
        elif re.fullmatch(r"guides/[^/]+\.md", f):
            out[f], fits = merge_guide(b or "", m, t)
            guides.add(f)
            lost += [] if fits else [f]
        else:
            text, fits = merge_lines(b or "", m, t)
            if fits:
                out[f] = text
            else:
                lost.append(f)
    modes = {f: (repo / f).stat().st_mode & 0o777 for f in out if (repo / f).is_file()}
    git("reset", "--hard", "--quiet", new)
    for f, text in out.items():
        p = repo / f
        if text is None:
            p.unlink(missing_ok=True)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text) if isinstance(text, bytes) else p.write_text(text)
        p.chmod(modes.get(f, 0o644))
    if guides:
        for m in json.loads((repo / "machines.json").read_text()).values():
            if isinstance(m, dict) and m.get("guide") in guides:
                discover.write_guide_section(repo / m["guide"], m.get("extras") or {})
    left = [f for f in git("diff", "--name-only", "-z", new).stdout.split("\0") if f]
    say("The newest version is in" + (", with this computer's own changes kept in: " + ", ".join(left) + ". Share them with: computerctl guide --sync" if left else "."))
    for f in lost:
        say(f"{f} was changed here and on GitHub in the same place: GitHub's version is used. Yours: git -C {repo} show {BACKUP}:{f}")
    return left, lost


if __name__ == "__main__":
    try:
        pull(sys.argv[1])
    except Stopped as e:
        sys.exit(f"The update stopped, nothing was changed: {e}")
