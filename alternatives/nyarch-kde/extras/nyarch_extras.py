#!/usr/bin/env python3
"""Settings-file edits for nyarch-extras.sh. Text in, text out; the shell script does the rest.

  ini-get  FILE SECTION KEY            print the active "KEY = value" line, or nothing
  ini-set  FILE SECTION KEY VALUE      print FILE with KEY = VALUE (inserted under SECTION if missing)
  ini-raw  FILE SECTION KEY            print KEY's first line as written, commented or not
  ini-put  FILE KEY LINE|-             print FILE with KEY's line put back as LINE ("-" = remove KEY's line)
  ala-add  FILE IMPORT                 print alacritty.toml importing IMPORT (exit 3 = can't do it safely)
  ala-del  FILE IMPORT                 print alacritty.toml without our import
  ala-has  FILE IMPORT                 exit 0 if alacritty.toml imports IMPORT
  kc-set   FILE GROUP KEY VALUE        print KDE-style config FILE with [GROUP] KEY=VALUE
  kc-delg  FILE GROUP                  print FILE without [GROUP]
  kc-delk  FILE GROUP KEY              print FILE without KEY in [GROUP]
  ff-merge FILE ASCII [STRUCTURE]      print FILE (your fastfetch config, or nothing) with only its logo
                                       swapped for Nyarch's text logo ASCII; everything else is kept.
                                       With no modules in FILE, STRUCTURE (fastfetch --print-structure,
                                       e.g. "Title:Separator:OS:...") becomes the module list.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib

MARK = "# nyarch-extras"
BEGIN = "# >>> nyarch-extras (remove with: nyarch-extras.sh terminal off)"
END = "# <<< nyarch-extras"


# ----------------------------------------------------------------------------- INI (colour tool)

def _key_re(key: str, active_only: bool) -> re.Pattern:
    lead = r"^\s*" if active_only else r"^\s*#?\s*"
    return re.compile(lead + re.escape(key) + r"\s*=")


def ini_get(text: str, key: str) -> str | None:
    rx = _key_re(key, True)
    return next((l for l in text.splitlines() if rx.match(l)), None)


def ini_raw(text: str, key: str) -> str | None:
    rx = _key_re(key, False)
    return next((l for l in text.splitlines() if rx.match(l)), None)


def ini_del(text: str, key: str) -> str:
    rx = _key_re(key, False)
    return "\n".join(l for l in text.splitlines() if not rx.match(l)) + "\n"


def ini_set(text: str, section: str, key: str, value: str) -> str:
    if "\n" in value:
        raise SystemExit("value must be one line")
    new = f"{key} = {value}"
    rx = _key_re(key, False)
    out, done = [], False
    for line in text.splitlines():
        if rx.match(line):
            if not done:
                out.append(new)
                done = True
            continue                       # drop duplicates, commented or not
        out.append(line)
    if not done:
        idx = next((i + 1 for i, l in enumerate(out) if l.strip() == f"[{section}]"), None)
        if idx is None:
            out += [f"[{section}]", new]
        else:
            out.insert(idx, new)
    return "\n".join(out) + "\n"


def ini_put(text: str, key: str, line: str | None) -> str:
    """Put KEY back the way it was: LINE, or commented out when LINE is None."""
    rx = _key_re(key, True)
    out, done = [], False
    for l in text.splitlines():
        if rx.match(l):
            if not done:
                out.append(line if line is not None else "#" + l.lstrip())
                done = True
            continue
        out.append(l)
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------- Alacritty

def _parse(text: str) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"alacritty.toml doesn't parse ({e}); not touching it") from None


def ala_has(text: str, imp: str) -> bool:
    gen = _parse(text).get("general", {})
    return isinstance(gen, dict) and imp in gen.get("import", [])


def ala_add(text: str, imp: str) -> str:
    data = _parse(text)
    if ala_has(text, imp):
        return text if text.endswith("\n") or not text else text + "\n"
    if "import" in data:
        raise SystemExit(3)                # old top-level import: leave it to the person
    gen = data.get("general")
    line = f'import = ["{imp}"]  {MARK}'
    if isinstance(gen, dict) and "import" in gen:
        raise SystemExit(3)                # they already import things; don't rewrite their list
    lines = text.splitlines()
    if isinstance(gen, dict):
        idx = next((i for i, l in enumerate(lines) if l.strip() == "[general]"), None)
        if idx is None:
            raise SystemExit(3)            # [general] written some other way (inline / dotted)
        lines.insert(idx + 1, line)
    else:
        while lines and lines[-1].strip() == "":
            lines.pop()
        lines += ([""] if lines else []) + [BEGIN, "[general]", f'import = ["{imp}"]', END]
    new = "\n".join(lines) + "\n"
    if not ala_has(new, imp):
        raise SystemExit("couldn't add the import cleanly; not touching alacritty.toml")
    return new


def ala_del(text: str, imp: str) -> str:
    out, inside = [], False
    for line in text.splitlines():
        if line.strip() == BEGIN:
            inside = True
            if out and out[-1].strip() == "":
                out.pop()
            continue
        if inside:
            if line.strip() == END:
                inside = False
            continue
        if line.rstrip().endswith(MARK) and imp in line:
            continue
        out.append(line)
    if inside:
        raise SystemExit("start marker without end marker in alacritty.toml; edit it by hand")
    return "\n".join(out) + ("\n" if out else "")


# ----------------------------------------------------------------------------- KDE-style config (Haruna)

def _kc_groups(text: str) -> list[tuple[str | None, list[str]]]:
    """Split into (group name, lines) blocks; the first block holds lines before any group."""
    blocks: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in text.splitlines():
        m = re.fullmatch(r"\[([^\]]+)\]\s*", line)
        if m:
            blocks.append((m.group(1), []))
        else:
            blocks[-1][1].append(line)
    return blocks


def _kc_join(blocks) -> str:
    out: list[str] = []
    for name, lines in blocks:
        if name is not None:
            if out and out[-1].strip() != "":
                out.append("")
            out.append(f"[{name}]")
        out.extend(lines)
    while out and out[-1].strip() == "":
        out.pop()
    return "\n".join(out) + "\n" if out else ""


def _kc_check(*parts: str) -> None:
    for p in parts:
        if "\n" in p or "\r" in p:
            raise SystemExit("config values must be one line")


def kc_set(text: str, group: str, key: str, value: str) -> str:
    _kc_check(group, key, value)
    blocks = _kc_groups(text)
    for name, lines in blocks:
        if name == group:
            for i, l in enumerate(lines):
                if l.split("=", 1)[0].strip() == key and "=" in l:
                    lines[i] = f"{key}={value}"
                    break
            else:
                while lines and lines[-1].strip() == "":
                    lines.pop()
                lines.append(f"{key}={value}")
            return _kc_join(blocks)
    blocks.append((group, [f"{key}={value}"]))
    return _kc_join(blocks)


def kc_delg(text: str, group: str) -> str:
    return _kc_join([b for b in _kc_groups(text) if b[0] != group])


def kc_delk(text: str, group: str, key: str) -> str:
    blocks = _kc_groups(text)
    for name, lines in blocks:
        if name == group:
            lines[:] = [l for l in lines if not ("=" in l and l.split("=", 1)[0].strip() == key)]
    # Drop a group left empty by this.
    blocks = [b for b in blocks if b[0] is None or any(l.strip() for l in b[1])]
    return _kc_join(blocks)


# ----------------------------------------------------------------------------- fastfetch

def _strip_jsonc(text: str) -> str:
    """JSONC -> JSON: drop // and /* */ comments outside strings, and trailing commas."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True; out.append(c); i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise SystemExit("fastfetch config has an unclosed /* comment")
            i = j + 2
        else:
            out.append(c); i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def ff_merge(text: str, ascii_path: str, structure: str = "") -> str:
    """Keep the person's own fastfetch setup (or fastfetch's defaults) and swap only the logo."""
    data: dict = {}
    if text.strip():
        try:
            data = json.loads(_strip_jsonc(text))
        except json.JSONDecodeError as e:
            raise SystemExit(f"Your fastfetch config doesn't parse ({e}); not touching it") from None
        if not isinstance(data, dict):
            raise SystemExit("Your fastfetch config isn't a JSON object; not touching it")
    if "modules" not in data:
        # A config file without "modules" shows no information at all, so spell out the list
        # fastfetch shows by default.
        mods = [m for m in structure.strip().split(":") if re.fullmatch(r"[A-Za-z0-9]+", m)]
        if not mods:
            raise SystemExit("No module list to use; not writing a config that would show no information")
        data["modules"] = mods
    data.setdefault("$schema", "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json")
    # Alacritty can't show pictures; Nyarch's text logos carry their own colour codes.
    data["logo"] = {"type": "file-raw", "source": ascii_path, "padding": {"top": 1, "right": 2}}
    return "// Your fastfetch settings with Nyarch's logo (nyarch-extras.sh fastfetch on).\n" \
        + json.dumps(data, indent=4, ensure_ascii=False) + "\n"


# ----------------------------------------------------------------------------- main

def main(a: list[str]) -> int:
    if len(a) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    cmd, path = a[1], a[2]
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    if cmd == "ini-get" and len(a) == 5:
        line = ini_get(text, a[4])
        if line:
            print(line)
    elif cmd == "ini-raw" and len(a) == 5:
        line = ini_raw(text, a[4])
        if line:
            print(line)
    elif cmd == "ini-set" and len(a) == 6:
        sys.stdout.write(ini_set(text, a[3], a[4], a[5]))
    elif cmd == "ini-put" and len(a) == 5:
        key = a[3]
        sys.stdout.write(ini_del(text, key) if a[4] == "-" else _put_line(text, key, a[4]))
    elif cmd == "kc-set" and len(a) == 6:
        sys.stdout.write(kc_set(text, a[3], a[4], a[5]))
    elif cmd == "kc-delg" and len(a) == 4:
        sys.stdout.write(kc_delg(text, a[3]))
    elif cmd == "kc-delk" and len(a) == 5:
        sys.stdout.write(kc_delk(text, a[3], a[4]))
    elif cmd == "ala-add" and len(a) == 4:
        sys.stdout.write(ala_add(text, a[3]))
    elif cmd == "ala-del" and len(a) == 4:
        sys.stdout.write(ala_del(text, a[3]))
    elif cmd == "ala-has" and len(a) == 4:
        return 0 if text and ala_has(text, a[3]) else 1
    elif cmd == "ff-merge" and len(a) in (4, 5):
        sys.stdout.write(ff_merge(text, a[3], a[4] if len(a) == 5 else ""))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


def _put_line(text: str, key: str, line: str) -> str:
    # The saved line replaces whatever line (active or commented) the key has now.
    rx = _key_re(key, False)
    out, done = [], False
    for l in text.splitlines():
        if rx.match(l):
            if not done:
                out.append(line)
                done = True
            continue
        out.append(l)
    if not done:
        out.append(line)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.exit(main(sys.argv))
