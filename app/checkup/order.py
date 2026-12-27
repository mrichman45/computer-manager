"""Run a plan's commands in order. Shared by the app (runner.py) and the administrator helper (checkup-root); standard library only.

Every command knows which fixes it belongs to (its owners). When one fails, the rest of those fixes is skipped and the others
carry on: a wallpaper that can't be downloaded says nothing about the printer. A command without owners stops everything."""

STEP = "\x1eSTEP"
FAILED = "\x1eFAILED"


def run(steps, do, say):
    """steps: [(kind, what, owners, step)]; do(step) -> exit code. Returns the first error, or 0."""
    broken, first = set(), 0
    for n, (kind, what, owners, step) in enumerate(steps, 1):
        if owners and set(owners) <= broken:
            continue
        say(f"{STEP} {n}/{len(steps)} {kind}: {what}")
        rc = do(step)
        if rc == 0:
            continue
        if not owners:
            say(f"This step failed (exit {rc}), so the steps after it were not run.")
            return rc
        first = first or rc
        broken |= set(owners)
        say(f"This step failed (exit {rc}). The rest of these is skipped, and the others carry on: " + "; ".join(owners))
        for o in owners:
            say(f"{FAILED} {o}")
    return first
