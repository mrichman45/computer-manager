# Computer Manager: notes for Claude

One app for the owner's CachyOS computers (KDE Plasma 6, fish): Vantage/MSI Center replacement for the Legion Pro 7 16IRX8H, the Lenovo V14 G5
IRL (83HD: no Legion driver, Intel graphics only; its drivers are ported elsewhere, not here) and the MSI GF75; plus setup from each computer's
guide, stability tests and updates for all of them (HP 17, two desktops too). Modelled on `mrichman45/pad-control`. Owner: mrichman45.
Names: Legion Control until 0.2.0, Laptop Control until 1.0.0; Checkup (repo stability-tester, 60aed6a) came in with 1.0.0. The numbered notes
below were written before that: the app, paths, units and commands in them have been renamed, the history hasn't.

## Layout

- `app/hw.py`: all sysfs access. `SWITCHES` maps a setting to its driver files, first existing one wins. Reads go
  through `rd()`, which refuses anything that could wake the RTX.
- `app/computerctld`: root service, standard library only. One JSON question and answer per connection on
  `/run/computer-manager/sock` (root:wheel 0660). Idle unless asked, except the 2 s check while the fans are held.
- `app/computerctl`: CLI, also what the app and widget run. Sets KDE's touchpad switch over D-Bus. `check`,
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
  reports, ID 7, 960 bytes; the hidraw node with usage page 0xFF89), run by the user unit `computer-manager-light.service`. It also owns
  Fn+Space, Fn+F9, Fn+F11, Fn+F12 and Fn+Up/Down; legion-fn has the rest. Only the active stored profile is ever written, once.
  `lighting.load()` must never create the file: `transfer` has to find keyfx's looks not taken over yet.
- 0.8.0: MSI GF75 Thin 10SCXR (board MS-17F4), from msi-ec 0.19's source, which stability-tester installs through DKMS (its step
  `msi-ec`; firmware 17F4EMS1.1 = CONF_G1_1). All in `hw.py`: `msi()` is the driver's folder, `is_msi()` the maker. Values are words
  (`on`/`off`, `left`/`right`); `shift_mode` reads `unspecified` until one is chosen; the charge limit reads 0 when it was never set.
  `fan_mode` is left alone: its `advanced` runs a curve the driver can't show or set. Speaker tuning and `msi-session` stay in
  stability-tester; `computerctl` only calls `msi-speaker-tuning`. The nine Windows drivers he sent had no MSI Center in them.
- 0.9.0: the window looks like Vantage (the owner's wish, from 15 screenshots; without Lenovo's logos or names). `app/qml/`: Main.qml is the
  window (id `app`, state, commands, sidebar, search) and the other files use `app` from it; its own dark controls on Qt's Basic style, no
  Kirigami. `change()` is for settings (one at a time, `busy`), `query()` for looking. New pages go in `pages`, the stack in Main.qml, and `ALL`
  in render.py. `ICONS=folder` with a breeze theme gives screenshots with icons.
  `info.py` (cpu, memory, drives, battery, model), `desk.py` (screen, updates, auto close), `games.py`, `macros.py` (what a macro may be),
  `auto-close`, `legion/macro-keys` (EVIOCSKEYCODE_V2 on the c988 keyboard: number pad keys become KEY_MACRO codes 0x290 + digit; never grabs it).
  Colors per key: `[looks.NAME.keys]`, light's two-digit name = color; they belong to one look and never mix with a lower layer's.
- 0.9.1: System update settles the update reminders. The Konsole script ends with `computerctl updated $?` -> `desk.tell_reminders()`: Cachy-Update
  (`--check`, closes its open notification when nothing is left; closing its window early tells the reminders through ExecStopPost; state in `~/.local/state/arch-update`), KDE's
  Discover notifier (signal `org.kde.discover.NotifyNotifier`), and `last-update` of legion-session/msi-session. The weekly one only counts when
  nothing is left (held back packages aside).
- 0.9.2: `desk.leftovers()` / `clean()`: the questions of Cachy-Update's last steps, on the System update page (same commands, its KeepOldPackages
  settings). Cachy-Update still asks them itself in Konsole; the page shows what's still there. Root through pkexec (KDE's password dialog). Orphans
  go only when the names equal the list that was shown. Its services step needs root to look, so only a restart is offered.
- 0.9.3: no updater is a dependency (the owner's words: "It checks any tool that is an updater"). `UPDATERS`/`updaters()` finds what's there,
  `update_command()` picks cachy-update, arch-update, paru, yay, pikaur, then pacman (+ flatpak). `waiting()` lists repos, AUR and Flatpak; the weekly
  reminder goes by the repos only (`updates()`). Octopi's notifier watches pacman's database itself; Pamac's tray only follows its own schedule.
- 0.10.0: `app/tuning.py` (run by computerctld, settings in `/var/lib/computer-manager/tuning.json`): limits and curve in Custom mode only, read back
  after writing (the driver clamps to the firmware's range), Lenovo's values kept in `/run/computer-manager/tuning-before`. The curve is only offered
  when the driver's `fancurve_speed_unit` says `level`: older ones wrote percentages, probably why the fans ran near the top with legiond's curves
  on this board. RTX values only while the card is awake. Clocks: `legion/gpu-tuning` (NVML through ctypes, `computer-manager-gpu.service`), started by
  computerctld; `gpu-clocks-running` holds the boot id, so a crash switches the overclock off. No CPU voltage or multiplier: the driver has no working
  call for it on KWCN, and it would need raw MSR writes.
  `app/automation.py`: the settings of the three Legion scripts, still NAME=value in their .conf files (`moves.py` format).
  `desk.py`: `self_check()`/`self_update()` (git in `~/.local/src/computer-manager`), `firmware()` (fwupd, only on a click, only looks), `.pacnew` list.
- 0.11.0: no separate services any more (the owner: "weave the custom services into the program and remove them"). `app/power.py`, run by computerctld every
  2 s on a Legion, is legion-system + legion-power in Python; the shell scripts are in `tests/old/` and a test compares both in 40 situations. Off =
  `/var/lib/computer-manager/automation-off`. computerctld is Type=notify and starts before the login screen, because the RTX must be back by then;
  it always reports ready. Things that can't run in its sandbox go through systemd-run (`outside()`). `/run/legion-system/hdmi` keeps its path: a udev
  rule on the Legion touches it. In the session: one service, `computer-manager-session` (linked into graphical-session.target by the package), runs the
  parts in `session.py` as child processes; on/off in `~/.config/computer-manager/session.json`. `legion-session` is still the owner's shell script,
  started by it: the audio switching is only proven on his hardware. Still units of their own, started by computerctld: debounce, macros (they read
  key presses, so they get no network), gpu, job. Older notes here that name legion-system, computer-manager-fn/-light/-autoclose mean these parts.
- 1.0.0: renamed, and Checkup baked in (the owner's words). `app/checkup/` is its engine without PySide6 and without a window: `checks.py`, `health.py`, `steps.py`
  (guide steps), `discover.py` (scan), `runner.py` (plans), `root.py` + `app/checkup-root` (one password per session, polkit), `stability.py`, `guide.py`, `cli.py`
  (`computerctl setup|apply|stability|guide|review|machine`). `engine.py` = a process of its own that the pages ask through `computerctl engine '{"ask": ...}'`:
  socket `$XDG_RUNTIME_DIR/computer-manager-setup.sock`, one job at a time, ends 150 s after the last question; a stability test stops 60 s after the
  app is gone, fixes are always finished. Only the plan that was shown is applied, by its number. In QML: `Setup.qml` (id `setup`: state and commands), SetupPage, TestPage,
  GuidePage, PlanDialog, JobCard, Status; these three pages work without the root service. `guides/`, `steps/`, `machines.json`, `tools/` are read from the clone first
  (`util.repo_dir()`, also under its old folder name), else from /usr/share/computer-manager. Markers `checkup:fix-log` and `checkup:found` in guides stay.
  Files under `steps/*/files` are compared with what's installed on the computers: don't reword them.
  Old settings: `moved.py` (home folder, at each start of computerctl and the session service), `computer-manager.install` (post_install: /etc, /var/lib, /run, services;
  whether the keyboard filter was on comes from the journal, because pacman runs the old package's pre_remove first). The widget keeps its ID
  `org.laptopcontrol.widget`, so it stays in the panel. `tests/old/` keeps the old names: SYS_CODE is a hash of the scripts as they were on the Legion.
- 1.0.2: a search in "Found on this computer" (rows are hidden, not removed, so ticks stay). The scan asks the AUR which foreign packages it has:
  the owner's own programs (mousewright, scanwright, ...) were recorded as AUR apps, which would fail after a reinstall or fetch a stranger's package.
- 1.0.3 (released with 1.1.4): `gpu-app --steam` rewrites the Exec line of shortcuts Steam makes (`steam steam://rungameid/N`), which skipped steam-gpu. legion-session's
  menu_watch runs it when the desktop or `~/.local/share/applications` changes. It must not write when there's nothing to do: a write there triggers it again.
- 1.1.0: battery calibration (`app/calibration.py`, Power page, `computerctl calibrate`), only with a built-in battery (status `calibration` is null without one).
  None of the drivers can discharge on command, so the owner unplugs and plugs in when a notice asks: charge, unplug, drain to 6%, plug, recharge. computerctld runs it
  every 10 s, keeps the step in `/var/lib/computer-manager/battery-calibration.json` (sleep and restarts only pause it), takes the charge limit off and always puts it
  back (`put_back`; after three days by itself). `Reminder` in the session service shows the notices from `/run/computer-manager/battery-calibration` and holds off automatic
  sleep; the lid still works. 6% because KDE hibernates or shuts down at 5%.
  1.1.1: runs the battery down by itself (`Load`: SCHED_IDLE processes, one or two more or less every 10 s, aiming at capacity / 3.5 h, none added from 72 °C,
  fewer from 80 °C). Only while draining and unplugged; `auto` in the state file, on unless switched off.
- 1.1.2: the owner's `cpustat` fish function built in, with the battery: `app/cpustat.py` (`computerctl cpustat`, every second) and `LiveCard.qml` (Power, Diagnostics).
  While calibrating, computerctld keeps a point a minute (`trace` in the state file, thinned past 600) for the graph.
- 1.1.3: any laptop or desktop: `hw.batteries()` (every system battery, not only BAT*; peripherals have scope Device or hang off USB/Bluetooth/HID), `Laptop.kind()` (battery,
  else SMBIOS chassis type), `Laptop.names()` (maker + model, the mainboard for computers built from parts; JUNK filters what makers leave in). `machine.detect()` goes by model or
  mainboard only: until then the processor alone was enough, and the Legion's entry was `i9-`, so any i9 computer would have got its fixes. Same processor = only offered (`maybe`).
- 1.2.0: the dependencies woven in (the owner: "weave the dependencies into the program"); the package is x86_64 now and builds one C program.
  `app/native/cm-stress.c` -> `$(LIB)/cm-stress` (make build; makepkg's build()): `cpu SECONDS` (every core: AVX2/FMA matrices, integer mixing, a prime
  count; each answer checked against the first), `mem MB` (memtester's tests, mlocked as root), `gpu SECONDS [--nvidia]` (EGL + GLES2 through dlopen,
  off screen 1920x1080; each read-back frame must equal the first; picks the card by its /sys vendor, so without --nvidia the RTX isn't touched),
  `gpu-info --nvidia` (the health check's "can apps draw on it", instead of glxinfo). Exit 0 ok, 1 errors, 2 couldn't start, 3 driver failed.
  `checkup/smart.py`: drive health for checkup-root (NVMe admin passthrough, SATA through SG_IO), smartctl's JSON names. `checkup/pacdb.py`:
  checkupdates (repos' lists fetched into `$TMPDIR/computer-manager-db-UID`, then `pacman -Qu --dbpath`; no root, no fakeroot) and paccache's
  choice with alpm's vercmp; `clean cache` removes exactly the listed files with pkexec rm. `checkup/v4l2.py`: the camera check's capture.
  `legion/pw-json`: legion-session's jq filters (checked against jq itself). `desk.notify()`/`desk.ask()` + `computerctl notify|ask`: notify-send
  and kdialog through gdbus (ask = a critical notification with buttons; exit 0 yes, 1 no or expired, 2 cancel or closed, 3 nothing showed it).
  gpu-run sets prime-run's three variables itself. key-debounce falls back to `legion/words/en_US.dic` (SCOWL via wamerican; notice in COPYING).
  kde-inhibit stays: plasma-workspace depends on kde-cli-tools. Guide steps under `steps/` still use lspci and friends: they're the computers' files.
- 1.2.1: a plan that fails says which step (`Engine.outcome()`): "Step N of M failed: ...", without the afterwards notes of steps that may not have run
  (the MSI's setup showed every step's notes run together under "it stopped with a problem", 2026-12-26). On success the notes are one to a line.
- 1.2.2: the MSI and Legion gaming steps build `proton-ge-custom-bin` with `@aur`: CachyOS dropped GE-Proton from its repositories in 2026, so the one
  pacman install of every step's packages failed with "target not found" (MSI, 2026-12-26). The owner chose the AUR over proton-cachyos only.
- 1.2.3: the MSI's speaker tuning gets MSI's Nahimic download itself (address and SHA-256 from its support page, 2026-12-26); until then it was offered without the
  file, failed, and stopped every step after it. The support page only works with `?sub_product=`.
  Also 1.2.3 (Waywallen on the MSI, same day): `checkup/order.py` runs a plan for both runner.py and checkup-root. Each command has its fixes as owners, a failure skips
  only the rest of those and the others carry on (three single failures had each blocked the whole setup); commands without owners (sharing the guides) still stop.
  `@aur PKG` looks up the package's PackageBase (split packages; cloning a wrong name gives an empty folder), and installs only PKG and the others built with it that it needs.
- 1.2.4: the MSI's HyprKWin step had an `if` over several lines; `apply()` runs line by line, each in its own shell, so it could never work (MSI, 2026-12-26). A test now
  runs every step's commands through `bash -n` one by one. Libraries are never recorded or acted on as "removed apps" (`discover.LIBRARY`): the MSI's
  scan had `gcc-libs` and `libobjc`, most likely leftovers of Arch's split of gcc-libs.
- 1.2.5: `checkup/pull.py` brings in GitHub's version for `self_update()` and `guide --sync`: every check writes to the guide and machines.json inside the clone, so `git pull`
  refused and a rebase conflicted (MSI, 2026-12-26, three times). It merges by meaning (fix-log entries, JSON), leaves the result uncommitted on top of origin/main, and
  keeps how it was in `refs/computer-manager/before-update`. `computerctl self update` runs in the terminal it's typed in; `desk.terminal()` also takes Alacritty and others.
- 1.2.6: `steam-gpu` clears everything `intel-run` sets, as `game-gpu` already did. Started from an app that runs through intel-run, Steam kept `DXVK_FILTER_DEVICE_NAME=Intel` and gave
  every Proton game the Intel GPU, while `gpu-mode-steam` said nvidia (Legion, 2026-12-26).
- 1.2.7: the Legion's step `pad-control` became `mousewright`: Pad Control is part of Mousewright since its 0.11.0. The old step counted `/usr/local/lib/pad-control` as an
  old copy and deleted it, which is where Mousewright keeps the controllers' service now. Mousewright has no repo yet, so `install-mousewright` takes the newest `mousewright*.run`
  in Downloads, else runs the installed one's `install` again. That removes the pad-control package and keeps `/etc/pad-control`. Not yet tried on the Legion.
- 1.2.8: `kcm-webcam` is out on the Legion and wherever Mousewright 0.14.0 or later is (`webcams_in_mousewright()`): it sets webcams of every brand, and two programs
  restoring settings undid each other. The checks then offer to remove the page instead of installing it. The V14 and the HP keep it while they have no Mousewright.
- 1.2.9: Mousewright is called Gearwright since its 0.19.0 (it supports more than mice). The Legion's step is `gearwright` now; the installer and `webcams_in_gearwright()` still
  know the old name. Gearwright leaves a link `/usr/local/bin/mousewright`, which answers `--version` with the old name.
- 1.2.10: `install-gearwright` takes Gearwright from its GitHub releases (public since 2026-12-28) when that is newer than what's in Downloads or installed. The file in a
  release is the plain build; the owner's own copy has his device pictures inside and must never be uploaded.
- 1.2.11: 1.2.6's fix on the MSI: its step `gpu-switch` installed an older script than the one in its guide page, without `nvidia-run` and with those leftovers. Its check now finds the
  old `steam-gpu`; a MangoHud line added to the launchers is kept. Not tried on the MSI yet.
- 1.2.12: MSI step 018: the built-in mic at 20% (100% = +60 dB: clipped; measured from his recordings, 2026-12-28), and the MSI's noise filter as gentle as the
  other laptops' (25%, 400 ms), also in msi-session's own copy. Open there: all sound stopped during a Discord call (2026-12-28 about 00:17, WirePlumber "failed to configure
  si-standard-link"); he runs without msi-session, the noise filter and the speaker tuning to find out which.
  2026-12-29: Discord's silence in the next call was only its own mute in the system's volume list; the cut-out is still unexplained.
- 1.2.13: the Legion 9i 18IAX10 (83EY) is going to replace the 16IRX8H; both are supported. `hw.is_legion()` = any Legion, `hw.is_16irx8h()` (status `laptop.tuned`) = the
  laptop everything was measured on. Only that one gets power.py, tuning.py, keyboard-light, macro keys, Custom, and the driver files in `hw.ONLY_16IRX8H`. Never loosen that for the
  9i without readings from it: its driver (LenovoLegionLinux PR 417) has no fan curve, full-speed switch or limits, and register offsets that differ. `legion/other-legion` finds
  its sound devices and RTX address (the sibling has them at `80:1f.3` and `02:00`); it's a file of its own so `transfer` still sees legion-session as unchanged code.
  Profile `legion-9i`, steps copied from legion-i9 where they don't depend on the hardware. No NTFS steps: `steps.values()` would take Windows' second SSD for the games drive.
  Nothing has run on the real 9i yet: speaker amplifier, keyboard controller, PCI addresses, charge limit, Fn keys and sleep are all unknown.
- `app/computer-manager-job`: changes outside computerctld's sandbox (/etc, /usr/local), run as `computer-manager-job@JOB`.
- `app/qml/Main.qml` (app), `plasmoid/` (widget), `data/`, `PKGBUILD`, `Makefile`.

## Rules

- **Never wake the RTX to read something.** No nvidia-smi, no PCI config space, never `notify_dgpu`.
- Power limits, fan curve and RTX clocks are ours since 0.10.0 (the owner lifted his old "no overclocking" rule on 2026-12-23, for the Legion).
  Custom mode belongs to `tuning.py`; in the other modes `power.py` owns the power cap, CPU speed
  caps, fan boost and power-profiles-daemon. Never let both set the same thing. `legion-fn` owns the Fn keys' on-screen display.
- power-profiles-daemon writes `platform_profile` whenever its profile is set, which ends Custom mode (Legion, 2026-12-23, until 0.11.3; the old
  legion-system did it too). In Custom `power.py` leaves the daemon alone; computerctld sets it just before going there.
- Full-speed fans: KWCN firmware answers EBUSY outside Custom mode. `/run/computer-manager/fan-full` tells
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
- The repo is public or about to be: no names, serials, addresses, or makers' files. Run `make test` and `make qmltest` (needs PySide6) before every push. Bump `pkgver` for each change.
- Commit as `mrichman45 <mrichman45@gmail.com>`. Merge only when the owner says "merge it". He makes the releases.
- He uses fish: no heredocs in commands for him.

## Not yet tested on the real laptops

1.2.0 (built in this repo's tests only, on a machine without a GPU, NVMe, SATA or camera): cm-stress gpu on a real card and on the RTX (`--nvidia`),
the drive health on real NVMe and SATA drives, the camera capture, checkupdates against the real mirrors (and signed repository lists), the weekly
update question as a notification in Plasma, makepkg's CFLAGS with target_clones.

1.1.3 on the Legion (2026-12-25): the owner started a calibration and says it works; no readings seen yet. Still open, on each laptop: whether full is noticed, the notices, `kde-inhibit`, and the charge limit coming back.

1.0.0 on the Legion (2026-12-24): the upgrade, both services, every switch and the tuning settings came along (keyboard filter too), and the RTX sleeps on battery.
Its firmware won't go to Performance on battery, so since 1.0.1 that's refused and greyed out (`blocked_modes()`). Open: Custom on battery, the password prompt from
the engine, a real check, apply and stability test, `kde-inhibit`, sharing the guides.

Doom Eternal (2026-12-23, 0.11.7): Custom with 150 + 25 W is as fast as Performance (about 155 fps each) with 30 W less on the processor; +60 and +120 MHz core
work and are taken back, but gain nothing (RTX only 91% busy). Slow frames came 29.9 times a second: half of the screen's 60 Hz (it has 240). To prove: screen at
240 and 60 by turns, uncapped. Then: alt-tabbing "acts weird" (not described yet), headset switching last.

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
