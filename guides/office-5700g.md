# Office desktop (Ryzen 7 5700G): Linux guide

| | |
|---|---|
| **Hardware** | Mini-ITX desktop: ASRock B550M-ITX/ac, AMD Ryzen 7 5700G (8 cores, 16 threads) with Radeon graphics, 64 GB RAM. CachyOS is on the NVMe drive, where it replaced Windows; the Samsung 860 QVO SSD holds the copy of the old Windows files. The board's HDMI port is broken: the monitors run from DisplayPort through an MST hub, or one of them from a Trigger 6 USB display adapter |
| **System** | CachyOS, KDE Plasma |
| **Computer Manager profile** | `office-5700g` in [`machines.json`](../machines.json) |

This computer uses the **fish** shell (the CachyOS default).

> **Placeholders.** Personal details are replaced so this repo can be public:
> `<your-username>` your login name. Use your own when you copy a command.

**What to expect.** An office computer: documents, a calendar (Calvista), hearings on escribers.net in the
browser, and printing and scanning on the Canon (Scanwright).
CachyOS handles the three monitors (Wallpaper Engine on each), File Dump, printing and updates.
The full step-by-step setup is in the Office Desktop guide; this file holds the parts Computer Manager sets up
and checks.

---
<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this computer: the guide's steps

Every step below is a file in `steps/office-5700g/`: a test that says whether it's done, and the
commands that do it. **My setup** runs every step that isn't done, with one password prompt;
steps already done are skipped. Optional steps start unticked; `computerctl apply --optional` includes them.

| Step | Guide section | How |
|---|---|---|
| Monitor on the Trigger 6 USB display adapter (open-source mct_t6 driver) | Trigger 6 USB display adapter | optional (unticked) — only with the adapter plugged in |
| Runs for weeks without a restart (kernel updates don't break it, never sleeps) | 16. Updates and staying stable | automatic |
| Restarts by itself after a freeze or crash; drive warnings and monthly data check | Very high uptime | automatic |
| Shuts down cleanly before the UPS battery runs out | Very high uptime | automatic — only when a UPS is connected by USB |
| Keyboard filter: no more double letters from worn switches, on any keyboard you connect | Keyboards that type letters twice | automatic |

Computer Manager also checks updates, the LTS kernel, Secure Boot, NTFS tools and DNS.

---
## Trigger 6 USB display adapter

Step `trigger6` (optional) installs [mct_t6](https://github.com/projector22/Linux-driver-for-MCT-Trigger-6-USB-displays),
an open-source driver for USB display adapters with MCT's Trigger 6 chip. It appears only while the adapter is plugged in.

- **The ID:** Windows shows `0711:5621`, which is a stand-in its driver creates. On Linux, `lsusb -d 0711:` shows the
  real one. The driver accepts `0711:5600`-`561f` and `5650`-`565f`.
- **How far to trust it:** early software, tested by its author on a j5create dock and not on this adapter. Use it for a
  week, screens turning off overnight included, before relying on it for a hearing. An MST hub on the DisplayPort is
  the safer way.
- **Limits:** 1080p at 60 Hz, no HDMI sound, one monitor per video socket.
- **Pinned:** release 0.2.2 at a fixed commit, because it runs inside the kernel. DKMS rebuilds it for each new kernel.
- **Black screen:** `dkms status`, `lsmod | grep mct_t6`, `sudo dmesg | grep mct_t6`, then another USB 3 port.
- **Remove it:** unplug the adapter, `sudo pacman -Rns mct-t6-dkms`, restart.

---
## 16. Updates and staying stable

### Always on

This computer stays on for weeks at a time, so it's set up to keep working between restarts:

- **kernel-modules-hook** keeps the running kernel's modules after a kernel update. Without it, an
  update deletes them, and anything that loads a module later (a USB stick, for example)
  fails until a restart. `linux-modules-cleanup.service` removes the kept copies after the next restart.
- **Sleep is masked** (`sleep`, `suspend`, `hibernate`, `hybrid-sleep`): the screens still turn off, but
  the computer never sleeps, so File Dump and the printer stay connected.
- **fstrim.timer** trims the SSDs weekly.

### Very high uptime

The Office Desktop guide has the full list, including what Computer Manager can't do: the BIOS settings (**Restore on
AC/Power Loss: Power On**, **Power Supply Idle Control: Typical Current Idle**, memory at 3200), the UPS itself
and the monthly planned restart. Computer Manager does these parts:

- **`self-recovery`** loads the board's watchdog (`sp5100_tco`, which CachyOS blacklists) and has systemd feed it.
  If Linux stops answering for 60 seconds, the board restarts the computer; a kernel crash restarts it after 10.
  It also turns on drive warnings and the monthly scrub. Check: `sudo wdctl` and
  `systemctl show -p WatchdogDevice`.
- **`ups-shutdown`** (only with a UPS on USB) shuts down at 20% battery instead of about 2%.

Restart after a kernel or graphics update when it's convenient (Computer Manager's "reboot" check says when one
is waiting); everything keeps working until then.

---

<!-- checkup:found:start -->
<!-- checkup:found:end -->

---

<a id="key-debounce"></a>
## Keyboards that type letters twice

A hardware fault: worn or dirty switches register one press twice. The Logitech G613 does it in Windows too, and
a test on 2026-12-22 caught B coming back 30 ms after it was let go. Cleaning the switch (keyboard off, cap off,
compressed air, 20-30 presses) may cure it; otherwise the switch or keyboard needs replacing.

Step `key-debounce` hides it on Linux for **every keyboard that gets plugged in or paired**, with nothing to set
up. A root service takes each one over and types through a virtual keyboard, **NAME (filtered)**. A key that comes
back within 45 ms of being let go counts as a bounce. Presses have no added delay, held keys stay held, and
Shift, Ctrl, Alt and Meta aren't filtered. It has no network access and logs only totals per key. If it stops, the
keyboards type unfiltered.

Left alone on purpose:

- a laptop's own keyboard, so the touchpad keeps ignoring your palm while typing. Add `--builtin` to `ExecStart` if
  it ever starts doubling
- security keys and barcode scanners, which really type the same character twice within milliseconds. Skip
  another device with `--skip NAME`

A letter still doubles: `sudo systemctl kill -s USR1 key-debounce`, then `journalctl -u key-debounce -n 20` shows what
was dropped and which quick repeats (under 130 ms) were kept; raise the limit with `--ms 60`. Off:
`sudo systemctl disable --now key-debounce`. Plasma's **Bounce keys** doesn't suit this: it measures from one press to
the next, including the time the key is held, so a setting that catches the bounce also swallows real double letters.

One key still doubles because its switch is far gone (the G613's B also repeated after 68-120 ms, as slow as a real
double tap): give that key a longer limit with `--key B=125`, in a drop-in so Computer Manager's file stays as it is
(`/etc/systemd/system/key-debounce.service.d/keys.conf`). Repeats between 45 and
125 ms are then checked against the spelling dictionaries (`hunspell-en_us`, `hunspell-es_any`, `hunspell-he`):
"rabbit" keeps its bb, "bbird" becomes bird. In passwords and codes a quick "bb" becomes one b, so tap it slowly
there. Digits never get a longer limit, so the 77 in "177" stays.

---

## Fix log

Entries below are added automatically by Computer Manager when a problem it found has been fixed.

<!-- checkup:fix-log -->
