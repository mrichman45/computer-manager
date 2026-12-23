# Laptop Control: notes for Claude

Lenovo Vantage replacement for the owner's two laptops (CachyOS, KDE Plasma 6, fish): the Legion Pro 7 16IRX8H and the
Lenovo V14 G5 IRL (83HD: no Legion driver, Intel graphics only; its drivers are ported elsewhere, not here). Modelled on
`mrichman45/pad-control`. Owner: mrichman45. Called Legion Control until 0.2.0; keep names and texts right for both.

## Layout

- `app/hw.py`: all sysfs access. `SWITCHES` maps a setting to its driver files, first existing one wins. Reads go
  through `rd()`, which refuses anything that could wake the RTX.
- `app/laptopctld`: root service, standard library only. One JSON question and answer per connection on
  `/run/laptop-control/sock` (root:wheel 0660). Idle unless asked, except the 2 s check while the fans are held.
- `app/laptopctl`: CLI, also what the app and widget run. Sets KDE's touchpad switch over D-Bus. `check`,
  `remove-vantage`.
- `app/legion/`, `data/legion/`: Legion-only extras moved from stability-tester (0.4.0): webcam, rtx-hdmi-audio,
  key-debounce, legion-fn. Everything checks `is_legion()`; the udev rules check the model too.
- 0.6.0: also legion-system, legion-power, legion-session and the GPU tools, code unchanged. Units keep their names; both
  have an `ExecCondition` for the model, and the scripts check it too. Settings files are read after the defaults
  (`moves.py` finds what an old copy set differently). `legion_power` and `legion_session` are their switches.
  `/etc/modules-load.d/legion.conf` is written by the job, not packaged, so the V14 never loads that module.
  `ntfs-autofix.sh` stays in stability-tester (his data drive, not the laptop). `intel-run` too (its step 033).
- 0.7.0: keyboard lighting without keyfx or OpenRGB (the owner wants as few dependencies as possible: build it in instead).
  `app/lighting.py` = looks and settings file, `app/legion/keyboard-light` = the engine and USB protocol (ITE 048d:c988, hidraw feature
  reports, ID 7, 960 bytes; the hidraw node with usage page 0xFF89), run by the user unit `laptop-control-light.service`. It also owns
  Fn+Space, Fn+F9, Fn+F11, Fn+F12 and Fn+Up/Down; legion-fn has the rest. Only the active stored profile is ever written, once.
  `lighting.load()` must never create the file: `transfer` has to find keyfx's looks not taken over yet.
- 0.8.0: MSI GF75 Thin 10SCXR (board MS-17F4), from msi-ec 0.19's source, which stability-tester installs through DKMS (its step
  `msi-ec`; firmware 17F4EMS1.1 = CONF_G1_1). All in `hw.py`: `msi()` is the driver's folder, `is_msi()` the maker. Values are words
  (`on`/`off`, `left`/`right`); `shift_mode` reads `unspecified` until one is chosen; the charge limit reads 0 when it was never set.
  `fan_mode` is left alone: its `advanced` runs a curve the driver can't show or set. Speaker tuning and `msi-session` stay in
  stability-tester; `laptopctl` only calls `msi-speaker-tuning`. The nine Windows drivers he sent had no MSI Center in them.
- 0.9.0: the window looks like Vantage (the owner's wish, from 15 screenshots; without Lenovo's logos or names). `app/qml/`: Main.qml is the
  window (id `app`, state, commands, sidebar, search) and the other files use `app` from it; its own dark controls on Qt's Basic style, no
  Kirigami. `change()` is for settings (one at a time, `busy`), `query()` for looking. New pages go in `pages`, the stack in Main.qml, and `ALL`
  in render.py. `ICONS=folder` with a breeze theme gives screenshots with icons.
  `info.py` (cpu, memory, drives, battery, model), `desk.py` (screen, updates, auto close), `games.py`, `macros.py` (what a macro may be),
  `auto-close`, `legion/macro-keys` (EVIOCSKEYCODE_V2 on the c988 keyboard: number pad keys become KEY_MACRO codes 0x290 + digit; never grabs it).
  Colors per key: `[looks.NAME.keys]`, light's two-digit name = color; they belong to one look and never mix with a lower layer's.
- 0.9.1: System update settles the update reminders. The Konsole script ends with `laptopctl updated $?` -> `desk.tell_reminders()`: Cachy-Update
  (`--check`, closes its open notification when nothing is left; closing its window early tells the reminders through ExecStopPost; state in `~/.local/state/arch-update`), KDE's
  Discover notifier (signal `org.kde.discover.NotifyNotifier`), and `last-update` of legion-session/msi-session. The weekly one only counts when
  nothing is left (held back packages aside).
- 0.9.2: `desk.leftovers()` / `clean()`: the questions of Cachy-Update's last steps, on the System update page (same commands, its KeepOldPackages
  settings). Cachy-Update still asks them itself in Konsole; the page shows what's still there. Root through pkexec (KDE's password dialog). Orphans
  go only when the names equal the list that was shown. Its services step needs root to look, so only a restart is offered.
- 0.9.3: no updater is a dependency (the owner's words: "It checks any tool that is an updater"). `UPDATERS`/`updaters()` finds what's there,
  `update_command()` picks cachy-update, arch-update, paru, yay, pikaur, then pacman (+ flatpak). `waiting()` lists repos, AUR and Flatpak; the weekly
  reminder goes by the repos only (`updates()`). Octopi's notifier watches pacman's database itself; Pamac's tray only follows its own schedule.
- 0.10.0: `app/tuning.py` (run by laptopctld, settings in `/var/lib/laptop-control/tuning.json`): limits and curve in Custom mode only, read back
  after writing (the driver clamps to the firmware's range), Lenovo's values kept in `/run/laptop-control/tuning-before`. The curve is only offered
  when the driver's `fancurve_speed_unit` says `level`: older ones wrote percentages, probably why the fans ran near the top with legiond's curves
  on this board. RTX values only while the card is awake. Clocks: `legion/gpu-tuning` (NVML through ctypes, `laptop-control-gpu.service`), started by
  laptopctld; `gpu-clocks-running` holds the boot id, so a crash switches the overclock off. No CPU voltage or multiplier: the driver has no working
  call for it on KWCN, and it would need raw MSR writes.
  `app/automation.py`: the settings of the three Legion scripts, still NAME=value in their .conf files (`moves.py` format).
  `desk.py`: `self_check()`/`self_update()` (git in `~/.local/src/laptop-control`), `firmware()` (fwupd, only on a click, only looks), `.pacnew` list.
- 0.11.0: no separate services any more (the owner: "weave the custom services into the program and remove them"). `app/power.py`, run by laptopctld every
  2 s on a Legion, is legion-system + legion-power in Python; the shell scripts are in `tests/old/` and a test compares both in 40 situations. Off =
  `/var/lib/laptop-control/automation-off`. laptopctld is Type=notify and starts before the login screen, because the RTX must be back by then;
  it always reports ready. Things that can't run in its sandbox go through systemd-run (`outside()`). `/run/legion-system/hdmi` keeps its path: a udev
  rule on the Legion touches it. In the session: one service, `laptop-control-session` (linked into graphical-session.target by the package), runs the
  parts in `session.py` as child processes; on/off in `~/.config/laptop-control/session.json`. `legion-session` is still the owner's shell script,
  started by it: the audio switching is only proven on his hardware. Still units of their own, started by laptopctld: debounce, macros (they read
  key presses, so they get no network), gpu, job. Older notes here that name legion-system, laptop-control-fn/-light/-autoclose mean these parts.
- `app/laptop-control-job`: changes outside laptopctld's sandbox (/etc, /usr/local), run as `laptop-control-job@JOB`.
- `app/qml/Main.qml` (app), `plasmoid/` (widget), `data/`, `PKGBUILD`, `Makefile`.

## Rules

- **Never wake the RTX to read something.** No nvidia-smi, no PCI config space, never `notify_dgpu`.
- Power limits, fan curve and RTX clocks are ours since 0.10.0 (the owner lifted his old "no overclocking" rule on 2026-12-23, for the Legion).
  Custom mode belongs to `tuning.py`; in the other modes `power.py` owns the power cap, CPU speed
  caps, fan boost and power-profiles-daemon. Never let both set the same thing. `legion-fn` owns the Fn keys' on-screen display.
- power-profiles-daemon writes `platform_profile` whenever its profile is set, which ends Custom mode (Legion, 2026-12-23, until 0.11.3; the old
  legion-system did it too). In Custom `power.py` leaves the daemon alone; laptopctld sets it just before going there.
- Full-speed fans: KWCN firmware answers EBUSY outside Custom mode. `/run/laptop-control/fan-full` tells
  `power.py` to leave the fans alone.
- Not a Legion: `sync_kde()` sets power-profiles-daemon after a mode change, because it didn't follow
  `platform_profile` by itself on the V14 (seen 2026-12-22 with 0.2.0).
- V14 (83HD) `power_limits`: `app/limits.py` reads the BIOS's DPTF data vault and holds PL1/PL2 (intel-rapl-mmio) and the
  TCC offset for the mode's flags (odvp8 performance, odvp9 quiet), instead of thermald (which needed dbus-glib). The
  CPU type (odvp15) comes from /proc/cpuinfo: the kernel's DYTC reset (0x1ff, "balanced") clears it in the firmware.
  Never add the vault itself to the repo (it's Lenovo's); the tests build their own. V14 only, never the Legion.
- `winkey` is 1 while the key works; `gsync` is 1 for hybrid. The kernel's `platform_profile` never accepts
  `custom`, the driver's `powermode` (255) does.
- `igpumode` (disconnecting the RTX while running) is left out: `legion-system` wakes a missing card at boot, and
  removing it under the NVIDIA driver is untested.
- Run `make test` and `make qmltest` (needs PySide6) before every push. Bump `pkgver` for each change.
- Commit as `mrichman45 <mrichman45@gmail.com>`. Merge only when the owner says "merge it". He makes the releases.
- He uses fish: no heredocs in commands for him.

## Not yet tested on the real laptops

`rtx-hdmi-auto` exists only on the Legion (never in a repo), so transfer leaves `/usr/local/bin/rtx-hdmi-audio` in place
while it's there.

MSI GF75 (0.8.0): nothing yet, only a simulated msi-ec. Which side Fn is on from the factory, whether the modes survive a restart, and
the names of its fans and battery are unknown.

0.11.0 on the Legion (2026-12-23): the upgrade, both services, switches and settings kept, login screen, keyboard lights and Fn+Q work. Start took 20 s
(most likely powerprofilesctl, which was asked before the login screen could start) and was then taken for a sleep: fixed in 0.11.1 (ready in under 1 s; power-profiles-daemon answers about 15 s later). Open: headset, after sleep.
Lenovo's Custom mode: long 70 W, short 119 W, both 55 W, tau 56 s, CPU 97 °C, RTX 80 + 15 W and 87 °C, curve in levels 1 2 3 4 5 6 7 8 8 8. In Custom the
processor's own limit (powercap) follows cpu_long. The driver shows these same numbers in Quiet, where they aren't in use (the processor had 140 W).

0.11.3 on the Legion (2026-12-23): Custom stays, cpu_long 100 W reaches the processor and goes back to 70. `fan_unlock` = extreme cooling: 5600 rpm at 52 °C in
Custom with it, 1800 at 60 °C without, so since 0.11.4 only while hot. A curve isn't kept (`IGNORES_CURVE`). One doubt: the driver sends the table once per
point, each time from what the controller reports, so a whole curve may never have arrived; only a changed driver could tell.
0.11.4 there: Custom 2100 rpm at 59 °C; in a game gpu_boost 15 -> 25 W and back; the fans sped up at 80 °C but changed 4 times a minute, so since 0.11.5 they
wait for 4 s of heat and 30 s of calm.
0.11.5 there: fans steady. Doom Eternal, one scene, Custom: Lenovo's 80 + 15 W = 125 fps (RTX at 80 W, 1550 MHz); 150 + 25 W = 167 fps (136 W, 2340 MHz, so then its
clock is the limit, not power), 65 °C. cpu_both 75 instead of 55: nothing gained, about 4 °C warmer. 1% lows switched between about 70 and 110 fps every minute
or so with nothing changed: cause unknown.
0.11.6 there: Doom "acted weird" (not described yet) around 12:18-12:20, when `mode custom` was run while already in Custom. No Xid; NVRM only logs that it
can't get the platform power mode, at mode changes. Since 0.11.7 the same mode isn't written again, and limits are set again right after a change.
Open from 0.10.0: the ranges of the other limits, whether clocks survive the RTX's sleep, NVML's memory offset scale.

0.9.0: on the V14 `status`, `info` and `screen` work, and Performance gives 26 W (2026-12-23). Not yet: the window there, 0.9.1's reminders, and on the
Legion everything, above all macro-keys (does the c988 accept the new codes, do they come back, does recording get the right codes on Wayland),
adaptive refresh rate, auto close's app names, icons in the user's theme.

0.7.0's keyboard lighting works on the Legion (2026-12-22, also after a restart without keyfx). Not confirmed: Fn+Space, after sleep.

Legion (0.5.1, 2026-12-22): `transfer` kept his settings; `check` never woke the RTX (0.2.0); overdrive, Windows key,
camera and full-speed fans work (5600-5700 rpm in Custom, held 40 s, back to Performance); Fn+R works. Fn+Esc's signal
came for 1 of 2 presses, so since 0.5.2 legion-fn watches `fn_lock` itself. The RTX also sleeps on the charger with
nvidia-powerd running. Open: 0.6.0's move of legion-system and legion-session, Fn+Esc's pop-up in 0.5.2, RTX HDMI audio, the app window and the widget.
V14 (0.2.0, 2026-12-22): install, service, status, and changing mode, Fn lock and charge limit work from the terminal; it
offers `conservation_mode`, `fn_lock`, `usb_charging`. The owner approved 0.2.1's KDE power profile sync after trying it.
Open: the app, the widget, and 0.5.0's power limits (still 26 W after going to Balanced and back? do SEN1 and SEN2 exist as
thermal zones?).

RTX lost by the NVIDIA driver on the Legion (2026-12-22, driver 620.85.02): stuck "active", `nvidia-smi` "No devices
were found", nvidia-powerd quitting every 30 s; a full shutdown fixed it. First errors 12:33, about 10 minutes after a
resume and before this app was installed (13:21). Cause unknown.
