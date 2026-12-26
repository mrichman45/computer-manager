"""What the app's pages show about the laptop itself: processor, memory, drives, battery, model. Read by computerctl in your
own session, from sysfs and /proc only. Nothing here asks the graphics card anything (every sysfs read is hw.rd's)."""
import glob, os, platform, re
import hw

PROC = os.environ.get("COMPUTER_MANAGER_PROC", "/proc")
OS_RELEASE = os.environ.get("COMPUTER_MANAGER_OS_RELEASE", "/etc/os-release")


def text(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def num(path):
    return hw.number(hw.rd_safe(path))


def cpu():
    """Speed now and at most (GHz), and the busy and total counters: two readings give the load."""
    d = f"{hw.SYS}/devices/system/cpu"
    top = [v for v in (num(p) for p in glob.glob(f"{d}/cpu[0-9]*/cpufreq/cpuinfo_max_freq")) if v]
    cores = sorted((int(re.search(r"cpu(\d+)/cpufreq", p)[1]), v) for p, v in ((p, num(p)) for p in glob.glob(f"{d}/cpu[0-9]*/cpufreq/scaling_cur_freq")) if v)
    f = [int(x) for x in (text(f"{PROC}/stat").splitlines() or [""])[0].split()[1:9]]
    total = sum(f)
    return {"ghz": round(max(v for _, v in cores) / 1e6, 2) if cores else None, "max_ghz": round(max(top) / 1e6, 2) if top else None,
            "cores": [round(v / 1000) for _, v in cores], "throttle": num(f"{d}/cpu0/thermal_throttle/package_throttle_count"),
            "busy": total - f[3] - f[4] if len(f) == 8 else 0, "total": total}


def memory():
    m = dict(re.findall(r"^(\w+):\s+(\d+) kB", text(f"{PROC}/meminfo"), re.M))
    total, free = int(m.get("MemTotal", 0)) * 1024, int(m.get("MemAvailable", 0)) * 1024
    return {"total": total, "used": total - free}


def disk_of(dev):
    """/dev/nvme0n1p2 or /dev/mapper/x -> nvme0n1"""
    name = os.path.basename(os.path.realpath(dev))
    for _ in range(5):                                   # encrypted and LVM volumes sit on another one
        under = sorted(glob.glob(f"{hw.SYS}/class/block/{name}/slaves/*"))
        if not under:
            break
        name = os.path.basename(under[0])
    d = os.path.realpath(f"{hw.SYS}/class/block/{name}")
    return os.path.basename(os.path.dirname(d)) if os.path.exists(f"{d}/partition") else name


def drives():
    """Each mounted partition of a real drive once, biggest first; small ones such as /boot are left out."""
    seen, out = set(), []
    for line in text(f"{PROC}/self/mounts").splitlines():
        dev, where, kind = (line.split() + ["", "", ""])[:3]
        if not dev.startswith("/dev/") or dev in seen or kind in ("squashfs", "iso9660", "udf"):
            continue
        seen.add(dev)
        where = re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), where)
        try:
            s = os.statvfs(where)
        except OSError:
            continue
        total = s.f_blocks * s.f_frsize
        if total < 8e9:
            continue
        disk = disk_of(dev)
        out.append({"where": where, "disk": disk, "model": (hw.rd_safe(f"{hw.SYS}/class/block/{disk}/device/model") or "").strip(),
                    "used": total - s.f_bfree * s.f_frsize, "total": total})
    return sorted(out, key=lambda d: -d["total"])


def battery():
    for d in sorted(glob.glob(f"{hw.SYS}/class/power_supply/BAT*")):
        volt = num(f"{d}/voltage_min_design") or num(f"{d}/voltage_now") or 0

        def wh(what):
            e = num(f"{d}/energy_{what}")
            c = num(f"{d}/charge_{what}")
            return round(e / 1e6, 2) if e is not None else round(c * volt / 1e12, 2) if c is not None and volt else None
        now, full, design = wh("now"), wh("full"), wh("full_design")
        state, cycles, temp = hw.rd_safe(f"{d}/status"), num(f"{d}/cycle_count"), num(f"{d}/temp")
        power = num(f"{d}/power_now")
        if power is None and num(f"{d}/current_now") is not None:
            power = num(f"{d}/current_now") * (num(f"{d}/voltage_now") or 0) / 1e6
        watts = abs(power) / 1e6 if power else 0
        left = None
        if watts > 0.5 and now is not None:
            hours = now / watts if state == "Discharging" else (full - now) / watts if state == "Charging" and full else 0
            left = round(hours * 60) or None
        return {"percent": round(100 * now / full, 1) if now is not None and full else num(f"{d}/capacity"), "now": now, "full": full, "design": design, "cycles": cycles or None, "chemistry": hw.rd_safe(f"{d}/technology"),
                "temp": round(temp / 10) if temp else None, "watts": round(watts, 1), "minutes": left, "state": state}
    return None


def device(laptop=None):
    """Model, serial number, processor, memory, drives, system"""
    m = (laptop or hw.Laptop()).model()
    d = f"{hw.SYS}/class/dmi/id"
    name = re.search(r"^model name\s*:\s*(.+)$", text(f"{PROC}/cpuinfo"), re.M)
    osname = re.search(r'^PRETTY_NAME="?([^"\n]+)', text(OS_RELEASE), re.M)
    disks = []
    for b in sorted(glob.glob(f"{hw.SYS}/class/block/*")):
        size, model = num(f"{b}/size"), (hw.rd_safe(f"{b}/device/model") or "").strip()
        if size and model and not os.path.exists(f"{b}/partition") and num(f"{b}/removable") != 1:
            disks.append(f"{model} ({size * 512 / 1e12:.1f} TB)" if size * 512 >= 1e12 else f"{model} ({size * 512 / 1e9:.0f} GB)")
    rows = [("Model", m["name"]), ("Machine type", m["type"]), ("Serial number", hw.rd_safe(f"{d}/product_serial")),
            ("BIOS version", m["bios"]), ("BIOS date", hw.rd_safe(f"{d}/bios_date")),
            ("Processor", re.sub(r"\((R|TM)\)", "", name[1]) if name else ""), ("Memory", f"{memory()['total'] / 2**30:.1f} GB usable"),
            ("Drives", ", ".join(disks)), ("Computer name", platform.node()), ("System", osname[1] if osname else ""), ("Kernel", platform.release())]
    return [{"name": n, "value": v} for n, v in rows if v]
