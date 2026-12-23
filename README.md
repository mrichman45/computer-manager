# Laptop Control

A Lenovo Vantage and MSI Center replacement for Linux (KDE Plasma 6), for the Legion Pro 7 16IRX8H, the Lenovo V14 G5 IRL
(83HD) and the MSI GF75 Thin:
a small settings app, a panel widget and a command line tool. It uses the Legion driver (`lenovolegionlinux-dkms`) where
there is one, and the kernel's `ideapad_acpi`. It never wakes the RTX just to read something.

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

Overclocking and power limits of your own are left out on purpose: on the Legion, `legion-system` manages those.

**On the V14 G5 IRL**, which has no Legion driver or RTX, the power mode comes from the kernel's `platform_profile`, and
only the settings its drivers offer are shown. Changing the mode also sets KDE's power profile to match (on the Legion,
`legion-system` does that). Other Lenovo laptops work the same way.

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
Checkup installs; the kernel's own version refuses this laptop. The app shows what the driver offers there:

| Setting | Driver file in `/sys/devices/platform/msi-ec` |
|---|---|
| Quiet, Balanced, Performance, Turbo | `shift_mode`: `eco`, `comfort`, `sport`, `turbo` |
| Fans at full speed | `cooler_boost`, in any mode |
| Charge limit, 60% or 80% | the battery's `charge_control_end_threshold` |
| Camera | `webcam_block` and `webcam` |
| Fn key on the left | `fn_key` |
| Keyboard light | the LED `msiacpi::kbd_backlight` |
| Speaker tuning | Checkup's `msi-speaker-tuning`, from MSI's Nahimic |

Not offered: custom fan curves. The driver can switch to one (`fan_mode` = `advanced`) but not set it, so the fans stay on
whatever the laptop has.

Called Legion Control before 0.2.0.

## Legion extras

These came from the Legion guide in stability-tester and only work on a Legion; other laptops never show or run them.

| Setting | What runs |
|---|---|
| Camera | `legion/webcam` blocks the camera's USB device; a udev rule keeps it off after a restart |
| RTX HDMI audio | `legion/rtx-hdmi-audio`; `legion-system`'s automatic switching still works alongside it |
| Keyboard filter | `laptop-control-debounce.service` (root, no network); options in `/var/lib/laptop-control/debounce.json` |
| Lenovo keys | `laptop-control-fn.service` in your own session |
| Keyboard lighting | `laptop-control-light.service` in your own session (`legion/keyboard-light`) |
| Power automation | `legion-system.service` (root), with `legion/legion-power`: CPU speed and power cap, fans and RTX for each power mode |
| Session automation | `legion-session.service` in your own session: headsets, Steam's GPU, update reminder |

`gpu-run`, `game-gpu`, `steam-gpu` and `gpu-app` are links in `~/.local/bin`, so menu entries, Steam and Heroic find them
where they always were.

**Your own values** for these scripts go in files that updates don't touch, with the names from the top of each script:
`/etc/laptop-control/legion-system.conf`, `/etc/laptop-control/legion-power.conf` and
`~/.config/laptop-control/legion-session.conf`. For example `RED_PL1=130`; then restart the service.

`laptopctl transfer` takes over from the copies Checkup installed. It keeps their settings and puts a backup of the old
files in `/var/lib/laptop-control/` and `~/.local/state/laptop-control/`. A script whose code you changed is left alone, and
the differences are saved there. The old Webcam Switch widget goes; the camera is in the app and the panel widget.

## The app

Pages down the left side, laid out like Vantage: Home, Performance, Power, Display, Sound and camera, Input, Lighting, Macro keys,
System update, Diagnostics, Automation and Device details. Search finds a setting's page. A laptop only shows the pages it has something for.

| Page | New in 0.9.0 |
|---|---|
| Performance | processor speed and load, memory, drives; **Auto close** closes the apps you tick when a Steam game starts (`laptop-control-autoclose.service`, in your session) |
| Power | charge in Wh, wear, charge cycles, time left |
| Display | refresh rate and adaptive refresh rate, through KDE's `kscreen-doctor` |
| Lighting | a picture of the keyboard: click keys to give them their own color |
| Macro keys | Legion: recorded key presses on the number pad's 0 to 9 |
| System update | waiting updates (`checkupdates`), history, and an Install button that runs the updater you have in Konsole: Cachy-Update or Arch-Update, else paru, yay, pikaur or pacman. None is required. Updating here also settles the reminders of Cachy-Update, KDE's update icon and the weekly reminder (`laptopctl updated` does that by hand). Then it asks about what's left over: old package files, packages nothing needs, unused Flatpak parts, a restart (`laptopctl leftovers`, `laptopctl clean ...`) |
| Laptop Control's own version | on the System update page: looks at GitHub and installs with `makepkg -si`; firmware updates from fwupd are listed there too |
| Tuning | Legion, in Custom mode: CPU and RTX power limits, temperature limits and a fan curve. RTX clocks in every mode; a crash switches them off |
| Automation | Legion: the settings of `legion-system`, `legion-power` and `legion-session` |
| Diagnostics | temperatures, fans and load over the last five minutes; opens Checkup for hardware tests |

**Macro keys:** `laptop-control-macros.service` runs as root, only while there are macros. It doesn't take the keyboard over: it gives only the
keys with a macro another code in the kernel, and gives them their number back when it stops. Recording happens in the app's window; nothing
else you type is recorded. Macros are saved as plain text in `/var/lib/laptop-control/macros.json`, so don't put passwords in them.

Not taken over from Vantage: GPU overclock (no overclocking here), Network Boost, WiFi Security, Super Resolution, speaker noise cancelling
and Tobii.

## Keyboard lighting (Legion Pro 7 16IRX8H)

`keyboard-light` sets the 101 keys and the front light strip itself, over USB. It replaces keyfx and OpenRGB and needs
nothing but Python. In the app: pick a look, or **Change…** to edit one or make your own. Effects are wave, breathing,
rainbow, color shift, static, music visualizer and off, and keys you type can light up or send out a ripple. There are
separate looks for battery and for Steam games. Fn+Up/Down and KDE's Keyboard Backlight slider still set the brightness.

The settings are in `~/.config/laptop-control/keyboard.toml`, where you can also give one game its own look
(`[games.1245620]`) and choose what Fn+Space, Fn+F9, Fn+F11 and Fn+F12 do (`[fn]`). `laptopctl light` lists the looks,
`laptopctl light next` or `laptopctl light rainbow` changes them, and `laptopctl light edit rainbow speed=1.5` edits one.

It writes to the keyboard's memory once, to set its active profile to take colours from a program. The other stored profiles stay
as they are. To see whether the keyboard answers: `/usr/lib/laptop-control/legion/keyboard-light check`.

`laptopctl transfer` takes over keyfx's looks and Fn keys, removes keyfx and its panel widget (a backup goes to
`~/.local/state/laptop-control/`), and names the packages nothing needs any more. keyfx's launcher of tiles is gone: a key
set to `launcher` opens Laptop Control.

The commands and the table of lights come from OpenRGB (GPL-2.0-or-later) and were checked against LenovoLegionToolkit.

## Install

```
git clone https://github.com/mrichman45/laptop-control ~/.local/src/laptop-control
cd ~/.local/src/laptop-control
makepkg -si
sudo systemctl enable --now laptop-control.service
```

Your user has to be in the `wheel` group. Open **Laptop Control** from the app menu; for the panel icon, right-click
the panel, Add Widgets, Laptop Control.

Remove the hand-installed Lenovo Vantage and its GPU patch (`--dry-run` lists the files first; a backup goes to
`/var/lib/laptop-control/`):

```
sudo laptopctl remove-vantage
```

## Command line

`laptopctl status`, `laptopctl mode performance`, `laptopctl set charge_limit off`, `laptopctl graphics hybrid`;
`laptopctl --help` lists everything.

## The RTX stays asleep

- The service has no access to device files (`PrivateDevices=yes`), so it can't open `/dev/nvidia*`.
- Of the card itself it only reads the vendor, class and `runtime_status`, which the kernel answers without touching it.
- While the card sleeps, its temperature isn't asked for. The graphics mode is read once per start of the service.
- `laptopctl check` reads every value one at a time and reports any that wakes the card. Run it on battery with the
  RTX asleep.

## Good to know

- The firmware of the Legion only allows full-speed fans in Custom mode. Switching them on goes to Custom, and
  switching them off goes back. Fn+Q, another mode or stopping the service also ends it.
- `legion-system` sets the fan switches again every 30 seconds. The version in stability-tester leaves them alone
  while `/run/laptop-control/fan-full` exists; with an older one, the fans dip for up to 2 seconds each time.
- Charge limit and rapid charging exclude each other, so turning one on turns the other off.

GPL-3.0-or-later. See `LICENSE`.
