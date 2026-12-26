"""Work out which of our laptops this is, using machines.json."""

import json
from dataclasses import dataclass, field
from pathlib import Path

import hw

from .discover import merged_extras
from .util import read, repo_dir

PACKAGED = Path("/usr/share/computer-manager/machines.json")
REPO = Path(__file__).resolve().parents[2] / "machines.json"


@dataclass
class Machine:
    id: str
    label: str
    cpu: str
    product: str
    checks: list = field(default_factory=list)
    detected_by: str = ""
    health: list = field(default_factory=list)   # laptop health tests (checkup/health.py)
    limits: dict = field(default_factory=dict)   # {"cpu": °C, "gpu": °C} warning thresholds
    guide: str = "guides/README.md"              # this laptop's guide, relative to the repo
    extras: dict = field(default_factory=dict)   # things found on the laptop by the scan (discover.py)
    kernel: str = ""                             # the one kernel package this laptop should have
    steps: str = ""                              # folder of this laptop's guide steps, e.g. steps/legion-i9
    kind: str = ""                               # laptop or desktop
    maybe: str = ""                              # a profile with the same processor in another computer: only offered
    name: str = ""                               # your own name for it ("name" in machines.json, shared via GitHub)

    @property
    def display(self):
        """The name to show: your own name for this computer if you gave it one, else the profile's label."""
        return self.name or self.label


def profiles():
    """All laptop profiles. The copy in the repo clone wins, so edits there apply."""
    for path in (repo_dir() / "machines.json", REPO, PACKAGED):
        if path.exists():
            data = json.loads(path.read_text())
            return {k: v for k, v in data.items() if not k.startswith("_")}
    return {}


def nicknames():
    """Your own names for profiles ({id: name}), from "name" in machines.json. They're part of the repo,
    so Share on GitHub sends them with every computer. Fix log entries keep the profile label."""
    return {k: str(p["name"]).strip() for k, p in profiles().items() if str(p.get("name", "")).strip()}


def set_name(mid, name):
    """Save your name for a profile in the repo clone's machines.json ("" removes it). Returns the file."""
    path = repo_dir() / "machines.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: names are saved in the computer-manager clone.")
    raw = path.read_text()
    data = json.loads(raw)
    if mid not in data:
        raise KeyError(f"No profile '{mid}' in machines.json.")
    name = name.strip()
    if name:
        data[mid]["name"] = name
    else:
        data[mid].pop("name", None)
    path.write_text(json.dumps(data, indent=2) + ("\n" if raw.endswith("\n") else ""))
    return path


def cpu_model():
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            return line.split(":", 1)[1].strip()
    return "unknown"


def product_name():
    parts = [(hw.rd_safe(f"{hw.SYS}/class/dmi/id/{f}") or "").strip() for f in ("sys_vendor", "product_family", "product_name", "product_version", "board_vendor", "board_name")]
    return " ".join(p for p in parts if p) or "unknown"


def detect(override=""):
    """Returns a Machine; id 'unknown' = a computer without a guide. The model decides: a processor alone never does, because other
    computers have the same one, and the fixes of one computer can be wrong for another."""
    cpu, product = cpu_model(), product_name()
    this = hw.Laptop().model()
    profs = profiles()

    def make(mid, how):
        p = profs[mid]
        return Machine(mid, p.get("label", mid), cpu, product, list(p.get("checks", [])), how,
                       list(p.get("health", [])), dict(p.get("limits", {})), p.get("guide", "guides/README.md"),
                       merged_extras(p.get("extras", {}), mid), p.get("kernel", ""),
                       p.get("steps", ""), this["kind"], "", nicknames().get(mid, ""))

    def other(how, maybe=""):
        return Machine("unknown", this["name"], cpu, product, ["updates", "reboot", "dns"], how, kind=this["kind"], maybe=maybe)

    if override == "none":   # "none of these": general checks only
        return other("your choice")
    # Laptops are recognised by hardware only, so no names need to be stored in the repo.
    if override in profs:
        return make(override, "your choice")
    for mid, p in profs.items():
        if any(h.lower() in product.lower() for h in p.get("product", [])):
            return make(mid, "model")
    return other("", next((mid for mid, p in profs.items() if any(h.lower() in cpu.lower() for h in p.get("cpu", []))), ""))
