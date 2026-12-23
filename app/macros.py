"""Macro keys: what a macro may be. computerctld checks and stores them, legion/macro-keys plays them."""
WHEN = ("off", "always", "game")
KEYS = "0123456789"                                      # of the number pad
MAX_EVENTS, MAX_WAIT, MAX_REPEAT = 400, 10000, 20
# power, sleep, wake, reset-like keys: never from a macro
FORBIDDEN = {116, 142, 143, 205, 99}
EMPTY = {"when": "off", "keys": {}}


def check(m):
    """The macros, cleaned; ValueError with a sentence if something isn't allowed.
    {"when": "always", "keys": {"7": {"events": [[key code, 1 or 0, ms to wait before it], ...], "repeat": 1, "waits": true}}}"""
    if not isinstance(m, dict) or m.get("when") not in WHEN or not isinstance(m.get("keys"), dict):
        raise ValueError("that isn't a list of macros")
    out = {"when": m["when"], "keys": {}}
    for k, v in m["keys"].items():
        if k not in tuple(KEYS) or not isinstance(v, dict) or not isinstance(v.get("events"), list):
            raise ValueError("macros go on the number pad's keys, 0 to 9")
        if not 0 < len(v["events"]) <= MAX_EVENTS:
            raise ValueError(f"a macro has 1 to {MAX_EVENTS // 2} key presses")
        events = []
        for e in v["events"]:
            if not (isinstance(e, list) and len(e) == 3 and all(isinstance(x, int) and not isinstance(x, bool) for x in e)):
                raise ValueError("that isn't a macro")
            code, down, wait = e
            if not 0 < code < 248 or code in FORBIDDEN or down not in (0, 1):
                raise ValueError("a macro can't press that key")
            events.append([code, down, max(0, min(wait, MAX_WAIT))])
        repeat = v.get("repeat", 1)
        if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= MAX_REPEAT:
            raise ValueError(f"a macro can repeat 1 to {MAX_REPEAT} times")
        out["keys"][k] = {"events": events, "repeat": repeat, "waits": v.get("waits", True) is not False}
    return out
