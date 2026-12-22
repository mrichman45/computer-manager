"""Lenovo's power limits, without thermald. The V14 G5's BIOS holds a table (Intel DPTF's "data vault", in
/sys/devices/platform/INTC*/data_vault) with the CPU's power range for each power mode. A mode only raises a flag
(odvpN); on Windows, Intel's software then applies the table. This module does the same, with the standard library only.

  read_vault(bytes) -> {"rules": [(target, [(odv, op, value)])], "targets": {id: Target}, "temps": {table: [Trip]}}
  Keeper: picks the target for the current flags, sets the limits, and lowers the long-term one step by step while a
  sensor is at its limit, never below the table's minimum. The CPU's own overheating protection is separate and stays."""
import glob, lzma, os, struct, time
from collections import namedtuple

Target = namedtuple("Target", "name pl1_max pl1_min pl2 tcc table")      # milliwatts, °C below the CPU's maximum
Trip = namedtuple("Trip", "sensor limit step period")                    # m°C, milliwatts, seconds
HEADER, ENTRY, COMPRESSED = 0x1FE5, 0xA0D8, 0x40000000
MOST = 1 << 20                                                           # a vault is tens of kB; never unpack more
CPU_TYPE = {"i7": 6, "i5": 4, "i3": 3}                                   # odvp15 as the BIOS fills it in
OPS = {1: lambda a, b: a == b, 2: lambda a, b: a <= b, 3: lambda a, b: a >= b, 4: lambda a, b: a != b}
PL1, PL2 = (4000, 35000), (10000, 64000)                                 # whatever a table says, stay inside this


class BadVault(Exception):
    pass


def entries(data):
    """The vault's (name, value) pairs; unpacks it first where needed."""
    for _ in range(3):
        if len(data) < 12:
            raise BadVault("too short")
        sig, size, _, flags = struct.unpack_from("<HHII", data)
        if sig != HEADER or not 12 <= size <= len(data):
            raise BadVault("not a data vault")
        if not flags & COMPRESSED:
            break
        try:
            data = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=64 << 20).decompress(data[size:], MOST)
        except lzma.LZMAError as e:
            raise BadVault(f"can't unpack it: {e}") from e
    else:
        raise BadVault("packed too many times")
    at = size + 4 if data[size:size + 4] == b"KEYS" else size
    out = {}
    while at + 10 <= len(data) and struct.unpack_from("<H", data, at)[0] == ENTRY:
        n, = struct.unpack_from("<I", data, at + 6)
        at += 10
        if at + n + 8 > len(data):
            raise BadVault("cut off")
        name = data[at:at + n].rstrip(b"\0").decode("latin-1")
        at += n + 8                                      # the value's type and length come in between
        n, = struct.unpack_from("<I", data, at - 4)
        if at + n > len(data):
            raise BadVault("cut off")
        out[name] = data[at:at + n]
        at += n
    return out


def fields(data):
    """A table's values: numbers and texts, each with its type in front."""
    at, out = 0, []
    while at + 12 <= len(data):
        kind, v = struct.unpack_from("<IQ", data, at)
        at += 12
        if kind == 8:
            if at + v > len(data):
                raise BadVault("cut off")
            out.append(data[at:at + v].rstrip(b"\0").decode("latin-1"))
            at += v
        elif kind == 4:
            out.append(v)
        else:
            raise BadVault(f"unknown field type {kind}")
    return out


def odv_of(condition):
    """Which flag a condition number looks at; None: something this doesn't know."""
    if 19 <= condition <= 24:
        return condition - 19
    if 0x1000 <= condition < 0x2000:
        return condition - 0x1000 + 6
    return None


def read_vault(data):
    try:
        e = entries(data)
        v = fields(e["/shared/export/apat"])[1:]
        raw = {}
        for i in range(0, len(v) - 5, 6):
            tid, name, _, _, code, arg = v[i:i + 6]
            raw.setdefault(tid, {"name": name})[code.lower()] = arg
        targets = {}
        for tid, t in raw.items():
            if all(k in t for k in ("pl1max", "pl1min", "pl2powerlimit")):
                top = min(max(int(t["pl1max"]), PL1[0]), PL1[1])
                targets[tid] = Target(t["name"], top, min(max(int(t["pl1min"]), PL1[0]), top),
                                      min(max(int(t["pl2powerlimit"]), PL2[0]), PL2[1]),
                                      int(t["tccoffset"]) if "tccoffset" in t else None, t.get("psvt", "").lower())
        v = fields(e["/shared/export/apct"])[1:]
        rules, i = [], 0
        while i + 2 <= len(v):
            target, n = v[i:i + 2]
            i += 2
            conds = []
            for c in range(n):
                kind, _, _, op, arg = v[i:i + 5]
                i += 5 if c == n - 1 else 6                      # all but the last end with "and"
                if kind != 1:                                    # 1: always true, only there to fill up
                    conds.append((odv_of(kind), op, int(arg)))
            if target in targets:
                rules.append((target, conds))
        temps = {}
        for key, data in e.items():
            if key.lower().startswith("/shared/tables/psvt/"):
                f, trips = fields(data)[1:], []
                for i in range(0, len(f) - 11, 12):
                    _, sensor, _, period, kelvin10, _, _, _, step = f[i:i + 9]
                    trips.append(Trip(sensor.rsplit(".", 1)[-1], kelvin10 * 100 - 273150, max(int(step), 500), max(period / 10, 2)))
                temps[key.rsplit("/", 1)[1].lower()] = trips
    except (KeyError, ValueError, TypeError, AttributeError, struct.error, UnicodeError) as x:
        raise BadVault(f"this table looks different: {x!r}") from x
    if not targets or not rules:
        raise BadVault("no power limits in it")
    return {"rules": rules, "targets": targets, "temps": temps}


def pick(vault, flags):
    """The first rule that fits: flags is {number: value}."""
    for target, conds in vault["rules"]:
        if all(n is not None and op in OPS and OPS[op](flags.get(n, 0), want) for n, op, want in conds):
            return vault["targets"][target]
    return None


class Keeper:
    """Holds the limits. sys: /sys; cpuinfo: for the CPU type; save/load: remember what was there before, for off()."""

    def __init__(self, sys, cpuinfo="/proc/cpuinfo", save=lambda d: None, load=lambda: None, log=print, clock=time.monotonic):
        self.sys, self.save, self.log, self.clock = sys, save, log, clock
        self.cpu = self.cpu_type(cpuinfo)
        self.dev = next((os.path.dirname(p) for p in sorted(glob.glob(f"{sys}/bus/platform/devices/INTC*/data_vault"))), None)
        self.before = load()
        self.vault = self.target = self.pl1 = self.problem = None
        self.next_temp = 0

    @staticmethod
    def cpu_type(path):
        try:
            with open(path) as f:
                name = next((l for l in f if l.startswith("model name")), "")
        except OSError:
            name = ""
        return next((v for k, v in CPU_TYPE.items() if f" {k}-" in name), 0)

    def num(self, path):
        try:
            with open(path) as f:
                return int(f.read())
        except (OSError, ValueError):
            return None

    # ---------- the files ----------

    def rapl(self, which):
        """constraint file of the long_term / short_term limit"""
        for zone in ("intel-rapl-mmio:0", "intel-rapl:0"):
            for p in sorted(glob.glob(f"{self.sys}/class/powercap/{zone}/constraint_*_name")):
                try:
                    with open(p) as f:
                        if f.read().strip() == which:
                            return p[:-4] + "power_limit_uw"
                except OSError:
                    pass
        return None

    def tcc(self):
        for p in glob.glob(f"{self.sys}/class/thermal/cooling_device*/type"):
            try:
                with open(p) as f:
                    if f.read().strip() == "TCC Offset":
                        return os.path.dirname(p) + "/cur_state"
            except OSError:
                pass
        return None

    def sensor(self, name):
        """m°C, or None when it isn't there or says something impossible"""
        for p in glob.glob(f"{self.sys}/class/thermal/thermal_zone*/type"):
            try:
                with open(p) as f:
                    if f.read().strip() != name:
                        continue
            except OSError:
                continue
            v = self.num(os.path.dirname(p) + "/temp")
            if v is not None and 0 < v < 125000:
                return v
        return None

    def put(self, path, value):
        if path and value is not None and self.num(path) != value:
            with open(path, "w") as f:
                f.write(f"{value}\n")

    # ---------- the work ----------

    def usable(self):
        return bool(self.dev and self.cpu and self.rapl("long_term"))

    def start(self):
        """Read the table and note what was set before. Raises BadVault / OSError."""
        with open(f"{self.dev}/data_vault", "rb") as f:
            self.vault = read_vault(f.read(MOST))
        if not self.before:
            files = [self.rapl("long_term"), self.rapl("short_term"), self.tcc()]
            self.before = {p: self.num(p) for p in files if p and self.num(p) is not None}
            self.save(self.before)
        self.target = None

    def flags(self):
        out = {}
        for p in glob.glob(f"{self.dev}/odvp*"):
            v = self.num(p)
            if v is not None:
                out[int(p.rsplit("odvp", 1)[1])] = v
        out[15] = self.cpu                               # the kernel's switch to Balanced clears it in the firmware
        return out

    def step(self):
        """Call every few seconds."""
        t = pick(self.vault, self.flags())
        if not t:
            raise BadVault("no limits for this power mode")
        trips = self.vault["temps"].get(t.table, [])
        now = self.clock()
        if t != self.target:
            self.target, self.pl1 = t, t.pl1_max
            self.next_temp = now
            self.log(f"{t.name}: {t.pl1_min // 1000}-{t.pl1_max // 1000} W, bursts {t.pl2 // 1000} W")
        if now >= self.next_temp:
            self.next_temp = now + min((x.period for x in trips), default=10)
            temps = [(self.sensor(x.sensor), x) for x in trips]
            if not trips or any(v is None for v, _ in temps):
                self.pl1 = t.pl1_min                     # can't see how warm the laptop is: the cautious end
            elif any(v >= x.limit for v, x in temps):
                self.pl1 = max(t.pl1_min, self.pl1 - max(x.step for v, x in temps if v >= x.limit))
            elif all(v <= x.limit - 2000 for v, x in temps):
                self.pl1 = min(t.pl1_max, self.pl1 + min(x.step for _, x in temps))
        self.put(self.rapl("short_term"), t.pl2 * 1000)
        self.put(self.rapl("long_term"), self.pl1 * 1000)
        self.put(self.tcc(), t.tcc)

    def off(self):
        """Back to what was set before."""
        for p, v in (self.before or {}).items():
            try:
                self.put(p, v)
            except OSError as e:
                self.log("couldn't put back", p, e)
        self.before = self.vault = self.target = self.pl1 = None
        self.save(None)
