# Computer Manager

One app for our CachyOS computers (KDE Plasma 6), with a panel widget and a command line tool:

- **Settings**: a Lenovo Vantage and MSI Center replacement for the Legion Pro 7 16IRX8H, the Lenovo V14 G5 IRL (83HD) and the MSI
  GF75 Thin. Power modes, fans, charging, keyboard lighting, graphics, tuning.
- **My setup**: compares the computer with its guide and applies what's missing, in one go after a reinstall.
- **Stability test**: puts the processor, graphics, memory and drives to work and checks for errors. Works on any computer.
- **Guide**: this computer's own guide, with a log of what was fixed.
- **System update**: everything that's waiting, and what updates leave behind.

Until 1.0.0 the settings were an app called Laptop Control (Legion Control before that), and setup, tests and guides were Checkup, from the
`stability-tester` repo. `laptopctl`, `laptop-control`, `checkup` and `checkup-cli` still work.

## Install

```
sudo pacman -S --needed git base-devel
git clone https://github.com/mrichman45/computer-manager ~/.local/src/computer-manager
cd ~/.local/src/computer-manager
makepkg -si
sudo systemctl enable --now computer-manager.service
```

Coming from Laptop Control or Checkup, pacman asks whether to remove them: answer **y**. Your settings move along.

Your user has to be in the `wheel` group. Open **Computer Manager** from the app menu; for the panel icon, right-click the panel, Add
Widgets, Computer Manager. Keep the clone where it is: the app updates itself from it, and reads and shares the guides there.

## Setup, guides and tests

| Computer | Profile | Guide |
|---|---|---|
| Lenovo Legion Pro 7 16IRX8H | `legion-i9` | [guides/legion-i9.md](guides/legion-i9.md) |
| Lenovo Legion 9i Gen 10, 18IAX10 (83EY) | `legion-9i` | [guides/legion-9i.md](guides/legion-9i.md) |
| Lenovo V14 G5 IRL (83HD) | `lenovo-i7` | [guides/lenovo-i7.md](guides/lenovo-i7.md) |
| MSI GF75 Thin 10SCXR | `msi-gf75` | [guides/msi-gf75.md](guides/msi-gf75.md) |
| HP Laptop 17-cn0xxx | `hp-17` | [guides/hp-17.md](guides/hp-17.md) |
| Custom desktop, Gigabyte A520I AC, Ryzen 5 4600G | `desktop-4600g` | [guides/desktop-4600g.md](guides/desktop-4600g.md) |
| Office desktop, ASRock B550M-ITX/ac, Ryzen 7 5700G | `office-5700g` | [guides/office-5700g.md](guides/office-5700g.md) |

Computers are recognised by their model, never by the processor alone, so another computer with the same chip doesn't get the wrong guide. Any other laptop
or desktop works too: it's shown under its own name, with the general checks. [`machines.json`](machines.json) says which checks belong to which one, and each step of a guide
is a small script in [`steps/`](steps/) with a test and a fix. The app reads them from the clone, so an edit there counts straight away.

- **Every command is shown before it runs.** You enter your password once; then one small helper (`checkup-root`) runs the rest, so a long
  setup doesn't ask again. It ends a few minutes after the app is closed. If a step fails, the ones after it don't run.
- Steps that belong to you (your settings, building packages) run as you, not as root. Files are backed up before they're edited.
- What can't be automated safely (restarting, BIOS settings, Secure Boot keys) is listed to do by hand.
- **The scan:** each check also looks for apps, services and groups you added yourself and puts them in the guide. **Found on this computer**
  takes them out again.
- **Stability test:** about 15 or 45 minutes. The screen stays on. It stops if the app is closed. The tests are built in (processor, memory and
  graphics with results that are checked, and the drives' own health data), so nothing else needs installing. A report goes to your home folder.
- **Share on GitHub** sends the guide's fix log and the scan's finds to your other computers. It stops if your username is in the changes.

In a terminal: `computerctl setup` (check), `apply` (all fixes), `stability --quick`, `guide --sync`, `review`, `machine --set legion-i9`.

**Privacy.** The guides hold no names, addresses, network shares or drive IDs, only placeholders. What the app learns about a computer stays
in `~/.config/computer-manager/`. A name you give a computer is saved in `machines.json`, so sharing makes it public.

[`alternatives/`](alternatives/) has extras the app doesn't use: for now, [Nyarch's look on KDE](alternatives/nyarch-kde/).
[`tools/`](tools/) has the Elden Ring Save Manager updater and `aur-patched`.

## Settings

It uses the Legion driver (`lenovolegionlinux-dkms`) where there is one, and the kernel's `ideapad_acpi`. It never wakes the RTX just to
read something.

| Setting | Driver file |
|---|---|
| Power mode (as Fn+Q) | `PNP0C09:00/powermode` |
| Fans at full speed | `PNP0C09:00/fan_fullspeed`, `fan_unlock` |
| Charge limit | `PNP0C09:00/battery_conservation`, else `VPC2004:00/conservation_mode` |
| Rapid charging | `PNP0C09:00/rapidcharge` |
| Display overdrive | `PNP0C09:00/overdrive` |
| Fn lock | `VPC2004:00/fn_lock` |
| Windows key lock | `PNP0C09:00/winkey` |
| Touchpad | `PNP0C09:00/touchpad`, and KDE's own switch to match |
| USB charging while off | `VPC2004:00/usb_charging` |
| Graphics mode, hybrid or RTX only (after a restart) | `PNP0C09:00/gsync` |

On the Legion it also has power limits and RTX clocks of your own (Tuning).

**On the V14 G5 IRL**, which has no Legion driver or RTX, the power mode comes from the kernel's `platform_profile`, and
only the settings its drivers offer are shown. Changing the mode also sets KDE's power profile to match (on the Legion,
the power automation does that). Other Lenovo laptops work the same way.

**Lenovo's power limits (V14 G5 only).** A power mode there only raises a flag. On Windows, Intel's software reads it and
sets the CPU's power from Lenovo's table in the BIOS. The service does that itself (`app/limits.py`, nothing to install),
and switches `thermald` off if it's there, because the two would fight. It checks the mode every 2 seconds. While a
sensor is at the table's temperature limit, it lowers the long-term limit 1 W every 10 seconds, down to the mode's
minimum, and raises it again once the laptop is 2 °C cooler. For the i7:

| Mode | Long-term | Short bursts |
|---|---|---|
| Quiet | 12 to 16 W | 29 W |
| Balanced | 16 to 18 W | 45 W |
| Performance | 20 to 26 W | 51 W |

Switching it off, or stopping the service, puts the old limits back. The kernel's `ideapad-laptop` clears the CPU type in
the firmware when it switches to Balanced, which cost `thermald` the Performance limits; here it doesn't matter, because
the CPU type comes from the processor's own name.

**On an MSI (GF75 Thin 10SCXR)** the settings come from the full [msi-ec](https://github.com/BeardOverflow/msi-ec) driver, which
My setup installs; the kernel's own version refuses this laptop. The app shows what the driver offers there:

| Setting | Driver file in `/sys/devices/platform/msi-ec` |
|---|---|
| Quiet, Balanced, Performance, Turbo | `shift_mode`: `eco`, `comfort`, `sport`, `turbo` |
| Fans at full speed | `cooler_boost`, in any mode |
| Charge limit, 60% or 80% | the battery's `charge_control_end_threshold` |
| Camera | `webcam_block` and `webcam` |
| Fn key on the left | `fn_key` |
| Keyboard light | the LED `msiacpi::kbd_backlight` |
| Speaker tuning | `msi-speaker-tuning` from My setup, from MSI's Nahimic |

Not offered: custom fan curves. The driver can switch to one (`fan_mode` = `advanced`) but not set it, so the fans stay on
whatever the laptop has.

## Legion extras

These only work on a Legion; other laptops never show or run them. Keyboard lighting, power automation, Tuning, macro keys, fans at full speed,
the graphics switch and Custom mode were worked out on the **Legion Pro 7 16IRX8H** and only run there. Another Legion, such as the Legion 9i 18IAX10, gets
the rest, and session automation looks up the names of its sound devices.

| Setting | What runs |
|---|---|
| Camera | `legion/webcam` blocks the camera's USB device; a udev rule keeps it off after a restart |
| RTX HDMI audio | `legion/rtx-hdmi-audio`; the automatic switching still works alongside it |
| Keyboard filter | `computer-manager-debounce.service` (root, no network); options in `/var/lib/computer-manager/debounce.json` |
| Lenovo keys | `legion/legion-fn`, in your own session |
| Keyboard lighting | `legion/keyboard-light`, in your own session |
| Power automation | `power.py`, inside `computer-manager.service`: CPU speed and power cap, fans and RTX for each power mode |
| Session automation | `legion/legion-session`, in your own session: headsets, Steam's GPU, update reminder |

`gpu-run`, `game-gpu`, `steam-gpu` and `gpu-app` are links in `~/.local/bin`, so menu entries, Steam and Heroic find them
where they always were. Shortcuts that Steam makes for single games, on the desktop or in the app menu, are changed within about 10 seconds
to start through `steam-gpu`: as Steam writes them they skip the RTX and MangoHud. `gpu-app --remove "GAME"` puts one back.

**Your own values** for these scripts go in files that updates don't touch, with the names from the top of each script:
`/etc/computer-manager/automation.conf` and
`~/.config/computer-manager/legion-session.conf`. For example `RED_PL1=130`; then restart the service. The Automation page changes the same files.

`computerctl transfer` takes over from the separate copies the guide used to install. It keeps their settings and puts a backup of the old
files in `/var/lib/computer-manager/` and `~/.local/state/computer-manager/`. A script whose code you changed is left alone, and
the differences are saved there. The old Webcam Switch widget goes; the camera is in the app and the panel widget.

## The app

Pages down the left side, laid out like Vantage: Home, Performance, Tuning, Power, Display, Sound and camera, Input, Lighting, Macro keys,
My setup, Stability test, Guide, System update, Diagnostics, Automation and Device details. Search finds a setting's page. A laptop only shows the pages it has something for.

| Page | What it has |
|---|---|
| Performance | processor speed and load, memory, drives; **Auto close** closes the apps you tick when a Steam game starts (in your session) |
| Power | charge in Wh, wear, charge cycles, time left; battery calibration (laptops only) |
| Display | refresh rate and adaptive refresh rate, through KDE's `kscreen-doctor` |
| Lighting | a picture of the keyboard: click keys to give them their own color |
| Macro keys | Legion: recorded key presses on the number pad's 0 to 9 |
| System update | waiting updates (`checkupdates`), history, and an Install button that runs the updater you have in Konsole: Cachy-Update or Arch-Update, else paru, yay, pikaur or pacman. None is required. Updating here also settles the reminders of Cachy-Update, KDE's update icon and the weekly reminder (`computerctl updated` does that by hand). Then it asks about what's left over: old package files, packages nothing needs, unused Flatpak parts, a restart (`computerctl leftovers`, `computerctl clean ...`) |
| Computer Manager's own version | on the System update page: looks at GitHub and installs with `makepkg -si`; firmware updates from fwupd are listed there too. In a terminal: `computerctl self update`, instead of `git pull`: it keeps what this computer wrote in its guide |
| Tuning | Legion, in Custom mode: CPU and RTX power limits, temperature limits, and a fan curve where the fan controller takes one (the 16IRX8H ignores it). RTX clocks in every mode; a crash switches them off |
| Automation | Legion: what each power mode does, battery saving, headsets, Steam and reminders |
| Diagnostics | temperatures, fans and load over the last five minutes |

**Macro keys:** `computer-manager-macros.service` runs as root, only while there are macros. It doesn't take the keyboard over: it gives only the
keys with a macro another code in the kernel, and gives them their number back when it stops. Recording happens in the app's window; nothing
else you type is recorded. Macros are saved as plain text in `/var/lib/computer-manager/macros.json`, so don't put passwords in them.

Not taken over from Vantage: Network Boost, WiFi Security, Super Resolution, speaker noise cancelling
and Tobii.

## Keyboard lighting (Legion Pro 7 16IRX8H)

`keyboard-light` sets the 101 keys and the front light strip itself, over USB. It replaces keyfx and OpenRGB and needs
nothing but Python. In the app: pick a look, or **Change…** to edit one or make your own. Effects are wave, breathing,
rainbow, color shift, static, music visualizer and off, and keys you type can light up or send out a ripple. There are
separate looks for battery and for Steam games. Fn+Up/Down and KDE's Keyboard Backlight slider still set the brightness.

The settings are in `~/.config/computer-manager/keyboard.toml`, where you can also give one game its own look
(`[games.1245620]`) and choose what Fn+Space, Fn+F9, Fn+F11 and Fn+F12 do (`[fn]`). `computerctl light` lists the looks,
`computerctl light next` or `computerctl light rainbow` changes them, and `computerctl light edit rainbow speed=1.5` edits one.

It writes to the keyboard's memory once, to set its active profile to take colours from a program. The other stored profiles stay
as they are. To see whether the keyboard answers: `/usr/lib/computer-manager/legion/keyboard-light check`.

`computerctl transfer` takes over keyfx's looks and Fn keys, removes keyfx and its panel widget (a backup goes to
`~/.local/state/computer-manager/`), and names the packages nothing needs any more. keyfx's launcher of tiles is gone: a key
set to `launcher` opens Computer Manager.

The commands and the table of lights come from OpenRGB (GPL-2.0-or-later) and were checked against LenovoLegionToolkit.

## Laptop or desktop

The program works this out by itself on any computer: a built-in battery makes it a laptop (under any name Linux gives it; a mouse's or headset's battery
doesn't count), and without one it goes by the kind of case the maker stored in the BIOS. Desktops don't get the battery page.

## Battery calibration

On a computer with a built-in battery, the **Power** page can calibrate it: charge to 100%, run down to 6%, charge to 100% again. That teaches
the battery's meter where full and empty are, for when the percentage jumps or the laptop turns off with charge left. It doesn't bring back lost
capacity and wears the battery a little, so every few months at most.

It takes about 6 to 8 hours, and you can use the laptop meanwhile. The drivers can't empty the battery while it's plugged in, so notices tell you when to
unplug and plug in. Once it's unplugged it **runs down by itself** in about 3½ hours: the program keeps the processor busy, lets your own work go first and eases
off when the laptop gets hot. That can be switched off (`computerctl calibrate auto off`). The charge limit goes off meanwhile and comes back at the end, when you stop it, or after three days. Sleep, a restart or an empty
battery only pause it. In a terminal: `computerctl calibrate [start|stop]`.

## Watching it live

The **Live** card (Power and Diagnostics pages) shows the battery going down with a graph, the watts, and what the processor does: temperature, fans, the
clock speed of every core and how often heat slowed it down. During a calibration the graph covers all of it, also with the app closed meanwhile.
`computerctl cpustat` is the same in a terminal, updated every second (`computerctl cpustat once` for a single reading).

## The old Lenovo Vantage

Remove the hand-installed Lenovo Vantage and its GPU patch (`--dry-run` lists the files first; a backup goes to
`/var/lib/computer-manager/`):

```
sudo computerctl remove-vantage
```

## Command line

`computerctl status`, `computerctl mode performance`, `computerctl set charge_limit off`, `computerctl graphics hybrid`;
`computerctl --help` lists everything.

## The RTX stays asleep

- The service has no access to device files (`PrivateDevices=yes`), so it can't open `/dev/nvidia*`.
- Of the card itself it only reads the vendor, class and `runtime_status`, which the kernel answers without touching it.
- While the card sleeps, its temperature isn't asked for. The graphics mode is read once per start of the service.
- `computerctl check` reads every value one at a time and reports any that wakes the card. Run it on battery with the
  RTX asleep.

## Good to know

- The firmware of the Legion only allows full-speed fans in Custom mode. Switching them on goes to Custom, and
  switching them off goes back. Fn+Q, another mode or stopping the service also ends it.
- The power automation sets the fan switches again every 30 seconds. It leaves them alone
  while `/run/computer-manager/fan-full` exists; with an older one, the fans dip for up to 2 seconds each time.
- Charge limit and rapid charging exclude each other, so turning one on turns the other off.

GPL-3.0-or-later. See `LICENSE`.
