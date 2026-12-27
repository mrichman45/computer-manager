"""What the app's My setup, Stability test and Guide pages talk to.

The app only runs short commands (`computerctl engine WHAT [JSON]`), but checking, fixing and testing take minutes and one
password should do for all of it. So the first command starts this process, which keeps the results, the running job and the
administrator session. It answers one JSON line per connection on a socket only you can open, runs one job at a time, and
ends by itself when nobody has asked for a while. What gets applied is always the plan that was shown (`plan`, then `apply`
with its number); a command can't bring commands of its own.
"""

import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import discover, guide, runner
from .checks import FAIL, INFO, OK, WARN, Context, run_checks
from .machine import detect, nicknames, profiles, set_name
from .root import RootSession
from .stability import StabilityOptions, StabilityRun
from .util import stress

SOCKET = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/computer-manager-setup.sock"
LIB = Path(__file__).resolve().parent.parent
IDLE = 150               # seconds without a question before it ends; the app asks at least every 45 s
ALONE = 60               # seconds without a question before a stability test nobody watches stops
LOG_MAX = 4000
STAGES = {"cpu": "Testing the processor", "gpu": "Testing the graphics", "admin": "Waiting for your password", "ram": "Testing the memory",
          "disks": "Checking the drives", "log": "Checking the system log", "health": "Testing this computer's setup", "done": "Finished"}


class Refused(Exception):
    pass


def version():
    try:
        return (LIB / "VERSION").read_text().strip()
    except OSError:
        return "dev"


def tokens(text):
    """Guide text for Qt's Markdown: without the anchors and comments"""
    text = re.sub(r'^<a id="[^"]+"></a>\s*$', "", text, flags=re.M)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()
    # Qt's Markdown shows links in a dark blue nobody can read on this background, unless they bring a color
    text = re.sub(r"\[`([^`\]]+)`\]\(", r"[\1](", text)
    parts = re.split(r"(```.*?```|`[^`\n]*`)", text, flags=re.S)
    parts[::2] = [re.sub(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2"><span style="color:#a9c7ff">\1</span></a>', p) for p in parts[::2]]
    return "".join(parts)


def sections(path):
    """[{"anchor", "title", "level", "text"}]: the guide cut at its headings, so the page can jump to one"""
    out, anchor, fence = [{"anchors": [], "title": "", "level": 1, "text": ""}], None, False
    for line in Path(path).read_text(errors="replace").splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r'<a id="([^"]+)"></a>\s*$', line)
        if m:
            anchor = m[1]
            continue
        m = None if fence else re.match(r"(#{1,3})\s+(.+?)\s*$", line)
        if m:
            slug = re.sub(r"[^a-z0-9 -]", "", m[2].lower()).replace(" ", "-")
            out.append({"anchors": [a for a in (anchor, slug) if a], "title": m[2], "level": len(m[1]), "text": ""})
        else:
            out[-1]["text"] += line + "\n"
        if line.strip():
            anchor = None
    for s in out:
        s["text"] = tokens(s["text"])
    return [s for s in out if s["title"] or s["text"]]


class Engine:
    def __init__(self):
        self.lock = threading.RLock()
        self.asked = time.monotonic()
        self.cfg = guide.load_config()
        self.machine = detect(self.cfg.get("machine", ""))
        self.results, self.rev, self.when, self.notes = [], 0, 0, []
        self.failed = []                                 # titles of the fixes the last plan couldn't finish
        self.fixed_by = {}
        self.job = None                                  # {"kind", "title", "running", "step", "of", "line", "rc"}
        self.log, self.dropped = [], 0
        self.plan, self.plan_no = None, 0
        self.run, self.test = None, None
        self.over = threading.Event()

    # ---------- jobs ----------
    def busy(self):
        return bool(self.job and self.job["running"])

    def start(self, kind, title, work):
        with self.lock:
            if self.busy():
                raise Refused("something is still running: " + self.job["title"])
            self.job = {"kind": kind, "title": title, "running": True, "step": 0, "of": 0, "line": "", "rc": None}
            if kind != "check":
                self.log, self.dropped = [], self.dropped + len(self.log)

        def body():
            try:
                rc = work()
            except Exception as e:                       # a mistake in a check mustn't leave the page waiting forever
                self.say(f"Error: {e}")
                self.job["line"], rc = str(e), 1
            self.asked = time.monotonic()
            self.job.update(running=False, rc=rc or 0)
        threading.Thread(target=body, daemon=True).start()

    def say(self, text):
        with self.lock:
            if text.startswith(runner.FAILED):           # a fix that couldn't be finished; the line before it says so in words
                self.failed.append(text[len(runner.FAILED):].strip())
                return
            if text.startswith(runner.STEP):
                count, _, what = text[len(runner.STEP):].strip().partition(" ")
                n, of = count.split("/")
                what = what.split(": ", 1)[-1]
                self.job.update(step=int(n), of=int(of), line=what)
                text = "$ " + what
            self.log.append(text)
            if len(self.log) > LOG_MAX:
                self.dropped += len(self.log) - LOG_MAX
                self.log = self.log[-LOG_MAX:]

    # ---------- this computer ----------
    def about(self):
        m = self.machine
        return {"id": m.id, "label": m.label, "name": m.name, "display": m.display, "how": m.detected_by, "kind": m.kind, "cpu": re.sub(r"\((R|TM)\)", "", m.cpu),
                "maybe": {"id": m.maybe, "label": profiles()[m.maybe]["label"]} if m.maybe else None, "chosen": bool(self.cfg.get("machine"))}

    def check_work(self):
        """Look for things the guide doesn't cover yet, then run every check. The password is asked by the first one that needs it."""
        self.machine = detect(self.cfg.get("machine", ""))
        m, found, notes = self.machine, [], []
        self.job["line"] = "Looking for apps and settings the guide doesn't have yet"
        if m.id != "unknown":
            found = discover.scan(m, m.extras, self.cfg.get("ignored_findings", {}).get(m.id, []))
            discover.save_findings(m, found)
            m.extras = detect(self.cfg.get("machine", "")).extras
            discover.write_guide_section(guide.guide_path(self.cfg, m), m.extras)

        def progress(i, n, title):
            self.job.update(step=i + 1, of=n, line=title)
        res = run_checks(Context(m, gui=True, cfg=self.cfg), self.cfg.get("ignored", []), progress)
        if found:
            notes.append(f"Found {len(found)} new thing{'s' * (len(found) != 1)} on this computer and added {'them' if len(found) != 1 else 'it'} "
                         "to its guide: " + ", ".join(f.value for f in found[:8]) + ("…" if len(found) > 8 else ""))
        if m.id != "unknown":
            added = guide.record(self.cfg, m, [(c.id, c.title, r.status, r.detail, c.guide) for c, r in res], self.fixed_by)
            if added:
                notes.append("Added to the guide's fix log: " + ", ".join(added))
        with self.lock:
            self.fixed_by = {}
            self.results, self.notes, self.when = res, notes, time.time()
            self.rev += 1

    def show(self, c, r):
        fix = r.fix if r.status in (FAIL, WARN) else None
        return {"id": c.id, "title": c.title, "status": r.status, "detail": r.detail, "manual": r.manual, "guide": c.guide, "optional": c.optional,
                "preference": c.preference, "ignored": c.id in self.cfg.get("ignored", []),
                "fix": fix and {"summary": fix.summary, "commands": [runner.display(l) for l in fix.script], "edits": bool(fix.python),
                                "danger": fix.danger, "after": fix.after}}

    # ---------- questions ----------
    def ask_state(self, rev=-1, log=0):
        with self.lock:
            out = {"machine": self.about(), "job": self.job, "rev": self.rev, "checked": self.when, "test": self.shown_test(),
                   "admin": RootSession.get(True).active, "log_end": self.dropped + len(self.log)}
            if log < self.dropped + len(self.log):
                out["log"] = self.log[max(0, log - self.dropped):]
                out["log_from"] = max(log, self.dropped)
            if rev != self.rev:
                out["results"] = [self.show(c, r) for c, r in self.results]
                out["notes"] = self.notes
                out["found"] = len(discover.items(self.machine.extras))
            return out

    def ask_profiles(self):
        nick = nicknames()
        return {"profiles": [{"id": i, "label": f"{nick[i]} ({p['label']})" if i in nick else p["label"]} for i, p in profiles().items()]}

    def ask_check(self):
        self.start("check", "Checking this computer", self.check_work)

    def ask_ignore(self, id, on):
        ignored = set(self.cfg.get("ignored", []))
        (ignored.add if on else ignored.discard)(id)
        self.cfg["ignored"] = sorted(ignored)
        guide.save_config(self.cfg)
        self.ask_check()

    def ask_machine(self, id):
        if self.busy():
            raise Refused("wait until it's done: " + self.job["title"])
        if id not in ("", "none") and id not in profiles():
            raise Refused("there's no such computer in the guides")
        self.cfg["machine"] = id
        guide.save_config(self.cfg)
        self.machine = detect(id)
        self.results, self.notes, self.when = [], [], 0
        self.rev += 1

    def ask_rename(self, name):
        if self.machine.id == "unknown":
            raise Refused("this computer has no guide yet")
        set_name(self.machine.id, name)
        self.machine = detect(self.cfg.get("machine", ""))

    def ask_found(self):
        return {"items": [{"id": i, "text": t} for i, t in discover.items(self.machine.extras)]}

    def ask_forget(self, ids):
        m = self.machine
        discover.remove_items(m, ids)
        ign = self.cfg.setdefault("ignored_findings", {}).setdefault(m.id, [])
        ign += [i for i in ids if i not in ign]
        guide.save_config(self.cfg)
        m.extras = detect(self.cfg.get("machine", "")).extras
        discover.write_guide_section(guide.guide_path(self.cfg, m), m.extras)
        self.ask_check()

    # ---------- fixing ----------
    def offer(self, plan, title, kind="apply"):
        self.plan_no += 1
        self.plan = (self.plan_no, plan, title, kind)
        return {"plan": {"number": self.plan_no, "title": title, "count": len(plan.items), "commands": [runner.display(l) for l in plan.script],
                         "edits": [t for t, _ in plan.python_steps], "dangers": plan.dangers, "after": plan.after, "previews": plan.previews,
                         "password": plan.needs_admin and not RootSession.get(True).active}}

    def ask_plan(self, ids):
        chosen = [(c, r) for c, r in self.results if c.id in ids and r.fix and r.status in (FAIL, WARN)]
        if not chosen:
            raise Refused("there's nothing to fix there any more; check again")
        return self.offer(runner.build_plan(chosen), chosen[0][1].fix.summary if len(chosen) == 1 else f"Setting up {self.machine.display}")

    def ask_plan_reapply(self):
        chosen = self.run.needs_reapply() if self.run else []
        if not chosen:
            raise Refused("nothing needs to be applied again")
        return self.offer(runner.build_plan(chosen), f"Applying fixes again on {self.machine.display}")

    def ask_apply(self, number):
        with self.lock:
            if not self.plan or self.plan[0] != number:
                raise Refused("that plan is out of date; look at it again")
            _, plan, title, kind = self.plan

            def work():
                self.job.update(of=len(plan.script), line="Preparing")
                self.failed = []
                notes, errors = runner.run_python_steps(plan)
                for line in notes + errors:
                    self.say(line)
                rc = 1 if errors else 0
                if plan.items:
                    self.fixed_by.update(plan.fixed_by)
                    if self.machine.id != "unknown":
                        guide.remember_fixes(self.machine, plan.fixed_by)
                rc = runner.execute(plan, True, on_line=self.say) or rc
                stopped = (self.job["step"], self.job["of"], self.job["line"])     # where it was when it ended
                if plan.items:                           # look at everything again, so the page shows what's true now
                    self.job.update(step=0, of=0)
                    self.check_work()
                self.job["line"] = self.outcome(rc, errors, stopped, plan.after_without(self.failed), self.failed, len(plan.items))
                return rc
            self.start(kind, title, work)
            self.plan = None

    @staticmethod
    def outcome(rc, errors, stopped, after, failed=(), count=0):
        """The card's line when a plan is done: which step failed, or what to do afterwards, one to a line.
        A fix that failed is named and its own afterwards note left out; the other fixes carried on."""
        n, of, what = stopped
        notes = "Afterwards:\n" + "\n".join("• " + a for a in after) if after else ""
        if errors:
            return "Couldn't finish: " + errors[0] + ". Nothing after it was run; the output says more."
        if rc == 126 and not n:
            return "The password wasn't given, so nothing was changed."
        if failed:
            rest = " Everything else was done." if len(set(failed)) < count else ""
            return "Couldn't finish: " + "; ".join(dict.fromkeys(failed)) + f".{rest} The output below says why." + ("\n" + notes if notes else "")
        if rc:
            return (f"Step {n} of {of} failed: {what}. The steps after it weren't run; the output below says why."
                    if n else f"It stopped with an error (exit {rc}); the output below says why.")
        return notes or "Done."

    # ---------- the stability test ----------
    def missing(self):
        """The parts that can't run: all of them need the built-in test program, the drive check only Python"""
        return [] if stress() else ["cpu", "gpu", "ram"]

    def shown_test(self):
        t = self.test
        out = {"missing": self.missing(), "known": self.machine.id != "unknown"}
        return dict(out, **{k: v for k, v in t.items() if k != "seen"}) if t else out

    def ask_test(self, quick=True, parts=("cpu", "gpu", "ram", "disk", "health")):
        opts = StabilityOptions.quick() if quick else StabilityOptions()
        for key in ("cpu", "gpu", "ram", "disk", "health"):
            setattr(opts, "do_" + key, key in parts)
        opts.do_health = opts.do_health and self.machine.id != "unknown"
        if not any(getattr(opts, "do_" + k) for k in ("cpu", "gpu", "ram", "disk", "health")):
            raise Refused("choose at least one test")
        t = {"stage": "Starting", "left": 0, "total": 0, "sample": None, "history": [], "results": [], "words": "", "overall": "", "report": "", "reapply": 0}

        def sample(s):
            t["sample"] = s
            t["history"] = (t["history"] + [[s.get("cpu_temp"), s.get("gpu_temp")]])[-900:]

        def stage(name, left, total):
            t.update(stage=STAGES.get(name, name), left=left, total=total)

        def work():
            run = self.run = StabilityRun(opts, gui=True, on_sample=sample, on_stage=stage, machine=self.machine, cfg=self.cfg,
                                          on_result=lambda r: t["results"].append({"title": r.title, "status": r.status, "detail": r.detail}))
            if self.job.get("stop"):
                run.cancel()
            run.run()
            overall, again, stopped = run.overall(), run.needs_reapply(), run._cancel.is_set()
            words = {OK: "Stable.", WARN: "Stable, with warnings worth a look.", FAIL: "Problems found."}[overall]
            if stopped:
                words = "Stopped early." + ("" if overall == OK else " " + words)
            if again:
                words += f" {len(again)} fix{'es' * (len(again) != 1)} from the guide should be applied again."
            t.update(stage="Stopped" if stopped else "Finished", left=0, total=0, words=words, overall=overall, report=str(run.report_path or ""), reapply=len(again))
            if self.machine.id != "unknown" and run.results:
                guide.record(self.cfg, self.machine, [(f"stability-{r.id}", f"Stability: {r.title}", r.status, r.detail, "") for r in run.results])
        with self.lock:
            self.start("test", "Stability test", work)
            self.test = t

    def ask_stop(self):
        if not self.busy() or self.job["kind"] != "test":
            raise Refused("no test is running")
        self.job["stop"] = True
        self.test["stage"] = "Stopping"
        if self.run and self.run.stage != "done":
            self.run.cancel()

    # ---------- the guide ----------
    def ask_guide(self):
        p = guide.guide_path(self.cfg, self.machine)
        return {"path": str(p), "sections": sections(p), "shared": guide.sync_script(p) is not None}

    def ask_plan_sync(self):
        lines = guide.sync_script(guide.guide_path(self.cfg, self.machine))
        if not lines:
            raise Refused("the guide isn't in a copy of the GitHub repo (~/.local/src/computer-manager), so there's nothing to share")
        return self.offer(runner.Plan(items=[], script=lines), "Sharing the guides on GitHub", "sync")

    def ask_guide_file(self, path):
        paths = self.cfg.setdefault("guide_paths", {})
        if path:
            if not Path(path).is_file():
                raise Refused("that file isn't there")
            paths[self.machine.id] = path
        else:
            paths.pop(self.machine.id, None)
        guide.save_config(self.cfg)

    def ask_quit(self):
        if self.busy() and self.job["kind"] not in ("test", "check"):
            raise Refused("fixes are still being applied")
        if self.run:
            self.run.cancel()
        self.over.set()

    # ---------- the socket ----------
    def answer(self, line):
        try:
            q = json.loads(line)
            what = q.pop("ask")
            func = getattr(self, "ask_" + str(what), None)
            if not func:
                raise Refused(f"unknown question: {what}")
            self.asked = time.monotonic()
            return {"ok": True, "version": version_at_start, **(func(**q) or {})}
        except (Refused, OSError, KeyError, ValueError, TypeError, AttributeError) as e:
            return {"ok": False, "error": str(e), "version": version_at_start}

    def watch(self):
        """Ends when nobody asks any more. A test nobody watches stops first; fixes are always finished."""
        while not self.over.wait(2):
            quiet = time.monotonic() - self.asked
            if self.busy():
                if quiet > ALONE and self.job["kind"] == "test" and self.run and not self.run._cancel.is_set():
                    self.run.cancel()
            elif quiet > IDLE:
                self.over.set()


version_at_start = version()


def serve():
    os.umask(0o077)
    try:
        with socket.socket(socket.AF_UNIX) as s:         # another one was started at the same moment
            s.connect(SOCKET)
            return 0
    except OSError:
        pass
    if os.path.lexists(SOCKET):
        os.unlink(SOCKET)
    server = socket.socket(socket.AF_UNIX)
    server.bind(SOCKET)
    server.listen(16)
    mine = os.stat(SOCKET).st_ino
    engine = Engine()
    threading.Thread(target=engine.watch, daemon=True).start()

    def talk(c):
        with c:
            c.settimeout(10)
            try:
                f = c.makefile("rw")
                f.write(json.dumps(engine.answer(f.readline())) + "\n")
                f.flush()
            except (OSError, ValueError):
                pass

    def accept():
        while True:
            c, _ = server.accept()
            threading.Thread(target=talk, args=(c,), daemon=True).start()
    threading.Thread(target=accept, daemon=True).start()
    engine.over.wait()
    try:
        if os.stat(SOCKET).st_ino == mine:
            os.unlink(SOCKET)
    except OSError:
        pass
    time.sleep(0.3)                                      # the last answer
    if engine.run and engine.busy():
        time.sleep(3)
    RootSession.get(True).close()
    return 0


def once(question):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(30)
        s.connect(SOCKET)
        f = s.makefile("rw")
        f.write(json.dumps(question) + "\n")
        f.flush()
        return json.loads(f.readline())


def ask(what, **more):
    """From computerctl: the answer, starting the engine if it isn't there (or is still the one from before an update)"""
    question = {"ask": what, **more}
    for attempt in range(2):
        try:
            r = once(question if attempt else {"ask": "state", "rev": 0})
        except (OSError, ValueError):
            r = None
        if r and r.get("version") != version() and not (r.get("job") or {}).get("running"):
            try:
                once({"ask": "quit"})
            except (OSError, ValueError):
                pass
            time.sleep(0.5)
            r = None
        if r:
            return once(question)
        if what in ("quit", "stop"):                     # nothing to end
            return {"ok": True}
        subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(LIB)!r}); sys.dont_write_bytecode = True; "
                          "from checkup.engine import serve; sys.exit(serve())"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            time.sleep(0.05)
            if os.path.exists(SOCKET):
                break
    try:
        return once(question)
    except (OSError, ValueError) as e:
        return {"ok": False, "error": f"the part that checks and tests didn't start: {e}"}
