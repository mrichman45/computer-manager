"""`computerctl cpustat`: the processor and the battery, live in a terminal. The owner's fish function of that name, with the battery
added. Reads sysfs in your own session (the RTX is never asked anything); only the calibration comes from computerctld."""
import shutil, sys, time
import hw, info
from calibration import EMPTY

WIDE = 40


def span(minutes):
    return (f"{minutes // 60} h " if minutes >= 60 else "") + f"{minutes % 60} min"


def bar(percent):
    n = round(WIDE * max(0, min(100, percent)) / 100)
    return "[" + "█" * n + "░" * (WIDE - n) + "]"


class View:
    def __init__(self, ask):
        self.ask, self.laptop, self.first = ask, hw.Laptop(), None

    def lines(self):
        cpu, bat = info.cpu(), info.battery()
        sensors = self.laptop.sensors(self.laptop.rtx())
        now = time.monotonic()
        if not self.first:
            self.first = (now, bat and bat["percent"], cpu["throttle"])
        out = ["CPU       " + (f"{sensors['cpu_temp']} °C" if sensors["cpu_temp"] else "no temperature")]
        if sensors["fans"]:
            unit = "%" if self.laptop.is_msi() else " rpm"
            out.append("Fans      " + ", ".join(f"{f['rpm']}{unit}" for f in sensors["fans"]))
        c = cpu["cores"]
        if c:
            out.append(f"Clock     average {sum(c) // len(c)} MHz, lowest {min(c)}, highest {max(c)}")
            out += [f"  {i:>3}-{min(i + 7, len(c) - 1):<3}" + "".join(f"{v:6}" for v in c[i:i + 8]) for i in range(0, len(c), 8)]
        if cpu["throttle"] is not None:
            out.append(f"Throttle  {cpu['throttle']} since startup (+{cpu['throttle'] - (self.first[2] or 0)} since you opened this)")
        if bat and bat["percent"] is not None:
            draining = bat["state"] == "Discharging"
            out += ["", f"Battery   {bar(bat['percent'])} {bat['percent']}%",
                    "          " + ", ".join(x for x in (bat["state"], f"{bat['now']} of {bat['full']} Wh" if bat["now"] is not None and bat["full"] else "",
                                                         f"{bat['watts']} W " + ("out" if draining else "in") if bat["watts"] else "",
                                                         span(bat["minutes"]) + (" until empty" if draining else " until full") if bat["minutes"] else "") if x)]
            if self.first[1] is not None and now - self.first[0] >= 1:
                out.append(f"          {bat['percent'] - self.first[1]:+.1f}% in {span(int(now - self.first[0]) // 60)} since you opened this")
        cal = (self.ask({"cmd": "status"}) or {}).get("calibration") if bat else None
        if cal and cal["running"]:
            out += ["", f"Calibration, step {cal['steps'].index(cal['step']) + 1} of {len(cal['steps'])}: {cal['title']}"]
            if cal["step"] == "drain" and bat["minutes"] and bat["percent"] > EMPTY:
                out.append(f"          about {span(round(bat['minutes'] * (bat['percent'] - EMPTY) / bat['percent']))} until {EMPTY}%")
        return out


def main(ask, once=False):
    view = View(ask)
    if once or not sys.stdout.isatty():
        print("\n".join(view.lines()))
        return 0
    sys.stdout.write("\033[?25l\033[2J")                 # no cursor, clean screen
    try:
        while True:
            wide, high = shutil.get_terminal_size()
            lines = (view.lines() + ["", "Ctrl+C to stop"])[:high - 1]
            sys.stdout.write("\033[H" + "".join(line[:wide - 1] + "\033[K\n" for line in lines) + "\033[J")
            sys.stdout.flush()
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        sys.stdout.write("\033[?25h\n")
