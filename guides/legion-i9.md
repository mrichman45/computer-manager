# Lenovo Legion i9: Linux guide

| | |
|---|---|
| **Hardware** | Lenovo Legion, Intel Core i9, NVIDIA RTX graphics, camera kill switch |
| **System** | CachyOS, KDE Plasma 6 |
| **Computer Manager profile** | `legion-i9` in [`machines.json`](../machines.json) |

Uses **Secure Boot** with sbctl, and **Alacritty** instead of Konsole.

The **Computer Manager** app in this repo checks that every fix below is still in place and still works.
**My setup** applies all of them in one go (after a reinstall, for example). When a problem
Computer Manager found gets fixed, it adds an entry to the [Fix log](#fix-log) at the bottom.

> **Placeholders.** Personal details are replaced so this repo can be public:
> `<your-username>` your login name · `<hostname>` the laptop's network name ·
> `<windows-drive-uuid>` the Windows partition's UUID (find it with `lsblk -f`) ·
> `<partition>` a partition such as `/dev/nvme0n1p3` · `<router-or-dns-ip>` an IP address on your network ·
> `<network-share>` a shared folder on your network. Use your own values when you copy a command.

---
## Reinstalling this laptop

1. Install CachyOS with **KDE Plasma**.
2. Install Computer Manager:
   ```bash
   sudo pacman -S --needed git base-devel
   git clone https://github.com/mrichman45/computer-manager ~/.local/src/computer-manager
   cd ~/.local/src/computer-manager && makepkg -si
   ```
3. Open **Computer Manager** from the app menu, go to **My setup**, and press **Check this computer**, then **Apply … fixes**.
   It recognises the laptop by its hardware, asks for your password once, applies every fix in this
   guide (including the apps and settings listed under "Also set up on this laptop"), then lists anything
   that has to be done by hand (rebooting, BIOS settings, Secure Boot keys).
4. After big updates, run **Stability test** with **This computer's setup** ticked to check the fixes still work.
   **Apply those fixes again** puts back anything an update broke.

---
## Updates and packages

<a id="reading-an-update-list"></a>
### Reading an update list

- Version numbers ending in `.1` (like `-2.1`) are CachyOS's optimised rebuilds. Changing to a plain
  number (`-2.1` → `-3`) is fine.
- **Kernel** (`linux-cachyos-*`) or **NVIDIA** packages in the list mean **reboot afterwards**.
- AUR packages are compiled on the laptop, so they take longer.
- Always update with `sudo pacman -Syu`. Never `pacman -Sy <package>` on its own: that's a partial
  upgrade and can break programs.
- Use `sudo <command>` rather than `sudo su`.

<a id="install-404"></a>
### "404" errors when installing a package

**Symptom:** `failed retrieving file ... The requested URL returned error: 404`
**Cause:** the package list is out of date; the server already has a newer version.
**Fix:**
```bash
sudo pacman -Syu <package>
# still 404? refresh everything and re-rank mirrors
sudo pacman -Syyu
sudo cachyos-rate-mirrors
```

<a id="uninstall"></a>
### Uninstalling programs

```bash
pacman -Qs <name>               # find the exact package name
sudo pacman -Rns <package>      # remove it and dependencies nothing else needs
flatpak list                    # Flatpak apps
flatpak uninstall <app>
```

<a id="nvidia-mismatch"></a>
### Update fails: `nvidia-utils ... breaks dependency ... required by lib32-nvidia-utils`

**Cause:** the new NVIDIA driver arrived, but CachyOS hadn't rebuilt the 32-bit copy yet. pacman takes
packages from the highest-priority repo (CachyOS's), even when Arch's `multilib` has the matching version.
**Fix:** find which repo has the matching version and name it:
```bash
pacman -Si lib32-nvidia-utils | grep -E 'Repository|Version'
sudo pacman -Syu multilib/lib32-nvidia-utils     # the repo that shows the new version
```
Then reboot. **Never** force it with `-dd` or `--overwrite`, and never ignore only `nvidia-utils`:
a mismatched driver means a black screen at boot.

### "Driver/library version mismatch" from nvidia-smi
An NVIDIA update was installed but the old driver is still loaded. Reboot.

### NVIDIA extras updating a day later
After a driver update, `opencl-nvidia`, `lib32-opencl-nvidia`, `nvidia-settings` and `libxnvctrl` may arrive
in a later update as CachyOS finishes rebuilding them. That's normal and safe. No reboot is needed for
these alone; restart apps that use OpenCL (Blender, DaVinci Resolve, AI tools).

<a id="kernel"></a>
### Kernel: one kernel, the LTS one

This laptop runs **only** `linux-cachyos-lts`, by choice:
- it changes the least, which matters with no second kernel to fall back on;
- fewer updates means fewer NVIDIA catch-ups, Secure Boot re-signs and reboots;
- nothing on this laptop needs a newer kernel (checked: NVIDIA, Wi-Fi, webcam, Secure Boot, Proton gaming).

The safety net instead of a second kernel is the **boot snapshots**: CachyOS snapshots the system before
updates, and the boot menu can start from one.

Kernel packages that belong together: `linux-cachyos-lts`, `linux-cachyos-lts-headers`,
`linux-cachyos-lts-nvidia-open`. Computer Manager's **Only the right kernel installed** check makes sure exactly these
are installed: it adds a missing piece, and removes any extra kernel (never the one that's running).
The kernel this laptop should use is set by `"kernel"` in `machines.json`; change it there if you switch.

**If a newer kernel is ever needed** (a new game or device that needs it), switch safely:
```bash
sudo pacman -S linux-cachyos linux-cachyos-headers linux-cachyos-nvidia-open
sudo sbctl verify                       # Limine (/boot/EFI/limine/limine_x64.efi) must be ✓; see Secure Boot below
# reboot, choose the new kernel, check `uname -r` and run Computer Manager's profile test, then:
sudo pacman -Rns linux-cachyos-lts linux-cachyos-lts-headers linux-cachyos-lts-nvidia-open
```
Never remove the running kernel before the new one has booted successfully.

To check for hardware problems a kernel change might fix:
```bash
journalctl -b -p err --no-pager | grep -iE 'firmware|driver|not supported|failed to load' | head -20
```

<a id="secure-boot"></a>
### Secure Boot after a kernel or bootloader update

Only Limine's own program (`/boot/EFI/limine/limine_x64.efi`) is signed with your key. Limine then checks
every kernel against fingerprints stored in its signed settings, so kernels don't need signing
(Computer Manager's step *Limine re-signs itself after every snapshot* sets this up). After an update that
includes the kernel (`linux-cachyos-lts`) **or the bootloader** (`limine`), sbctl re-signs Limine and
`limine-update` records the new kernel's fingerprint. To check before rebooting:
```bash
sudo sbctl verify                      # /boot/EFI/limine/limine_x64.efi should be ✓ signed
```
The NVIDIA driver doesn't need signing in this setup.

The laptop starts from `/boot/EFI/limine/limine_x64.efi` (`sudo efibootmgr`: the line matching `BootCurrent`).
`/boot/EFI/BOOT/BOOTX64.EFI` is only a backup copy, and updates don't refresh it. After a kernel or Limine
update, `sudo stat -c '%y  %n' /boot/limine.conf /boot/EFI/limine/limine_x64.efi` should show the same time for
both, or a newer one for `limine_x64.efi`. If not, run `sudo limine-enroll-config` before restarting.

`sbctl verify` also marks other files as not signed. Leave these alone (Computer Manager ignores them):
- **Kernels and snapshot kernels** under `/boot` (outside `/boot/EFI`). Signing changes the file, so its
  fingerprint no longer matches and Limine stops with a checksum error. Never run `sbctl-batch-sign`.
- **Windows' files** under `/boot/EFI/Microsoft/`. They're signed by Microsoft, and Windows boots because
  the keys were enrolled with `--microsoft`. Windows updates replace them anyway, and changing them can
  make BitLocker ask for its recovery key.

An older version of Computer Manager signed Windows' files on this laptop (Fix log, 2026-11-21 and 2026-11-25).
Take them off sbctl's list so it stops re-signing them after every update:
```bash
sudo sbctl list-files | grep -i '^/boot/EFI/Microsoft/'                       # see what's listed
sudo sbctl list-files | grep -i '^/boot/EFI/Microsoft/' | xargs -r -n1 sudo sbctl remove-file
```

<a id="shelly-remove"></a>
### Removing Shelly: "breaks dependency required by shelly-flatpak-backend"

```bash
sudo pacman -Rns shelly shelly-flatpak-backend
```
Shelly is CachyOS's default graphical package manager; reinstall it any time with `sudo pacman -Syu shelly`.

---

### AUR packages you fixed yourself (Kando, whatauri)

Some AUR build scripts need a local fix (Kando: the webpack line; whatauri: Tauri 2.2, npm instead
of pnpm, any .deb name). Keep each as an AUR clone in `~/.local/src/PKG` (`paru -G PKG`) with the fix
edited in. `aur-patched ignore PKG` stops `paru -Syu` from rebuilding it without the fix, and
`aur-patched update PKG` updates it with the fix kept. Computer Manager's *AUR packages you fixed yourself*
check does both: it flags any that system updates would rebuild, and offers an update (fixes kept)
when the AUR or the app's author has something newer.

## Terminal

<a id="konsole"></a>
### Using Alacritty instead of Konsole

1. System Settings → **Default Applications** → **Terminal Emulator** → **Alacritty**.
2. `sudo pacman -Rns konsole`
3. Dolphin's built-in terminal panel (F4) stops working; "Open Terminal Here" opens Alacritty.

If Alacritty ever breaks: **Ctrl+Alt+F3** gives a text login, and `sudo pacman -S konsole` brings Konsole back.

<a id="fastfetch"></a>
### Show fastfetch (with the CachyOS logo) in every terminal

CachyOS uses the **fish** shell. In `~/.config/fish/config.fish`:
```fish
function fish_greeting
    fastfetch --logo cachyos
end
```
The bash version (`if [ ... ]; then ... fi`) doesn't work in fish. If the greeting is missing, check that
your login shell is fish: `getent passwd $USER | cut -d: -f7` (change it with `chsh -s /usr/bin/fish`).

---

## Sound

<a id="speakers"></a>
### Speakers silent or quiet (TAS2781 amplifier)

Since kernel 6.18.57 (LTS), Linux sets up the Legion's speaker amplifiers (Texas Instruments TAS2781) by
itself, using the calibration Lenovo stored in the laptop at the factory. No extra script is needed.

- Check it: `journalctl -k -b | grep -i tas2781` should show the amplifier **bound** and
  **V1 data without CRC, accepting**, with no errors.
- Keep `/etc/modprobe.d/audio_disable_powersave.conf` (`power_save=0`). It stops the speakers going silent after idling.
- Speakers silent: shut down fully (not a restart), wait 10 seconds and turn the laptop on. The amplifiers only
  start clean after losing power.

**The old workaround.** Until December 2026 this laptop used `tas2781-fix`, a script that reset both amplifiers and
set them up by hand. That reset discards the factory calibration, and its author no longer maintains it. The setup step
**Speaker amplifiers run by the kernel** removes it. Don't use the script's own `--uninstall`: it also deletes the
power-saving file above. If a kernel ever breaks the speakers, start an older one from the boot menu (Snapshots) first.

---

<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this laptop: the guide's steps

Every setup section of the full Legion guide is a step in `steps/legion-i9/`: a test that says whether
it's done, and the commands that do it. **My setup** runs every step that isn't done, with
one password prompt. Steps already done are skipped. A file you've changed on this laptop (a config,
a script) is never overwritten: Computer Manager offers to save your version to the repo instead, with your
username, drive IDs and network replaced by placeholders. Optional steps start unticked;
`computerctl apply --optional` includes them.

Not automated, because they happen outside CachyOS or in another app's window: the BIOS settings
(install step 1), the installer itself (install steps 2–6), Secure Boot's Setup Mode and key
enrolment (section 17), Steam/Heroic settings, and Bottles (Flatpak only). Computer Manager still tests the ones it can and says what to do.

| Step | Guide section | How |
|---|---|---|
| Base packages the later sections rely on | Install step 7. First boot and checks | automatic |
| First-boot checks: multilib, firewall, snapshots, fish | Install step 7. First boot and checks | automatic |
| Computer name "legion" | 2. Kernel, power modes and fans | automatic |
| NTFS data drive mounts at /mnt/ntfsdrive | 1. The NTFS data drive | automatic — only when [ -n "$NTFS_UUID" ] |
| Proton prefixes for the NTFS Steam library live on the Linux drive | Games on the NTFS drive | automatic — only when [ -d /mnt/ntfsdrive/Games/SteamLibrary/steamapps ] |
| Dolphin doesn't offer the data drive twice or ask to mount Windows | Errors seen and fixes | automatic — only when [ -n "$NTFS_UUID" ] |
| NTFS USB drives open even after Windows (in-use mark cleared automatically) | USB drives that won't open after Windows | automatic |
| The LTS kernel starts by default | Kernel and stability settings | automatic |
| Drive health warnings, monthly scrub, and trim done once | Kernel and stability settings | automatic |
| LenovoLegionLinux: fans, Fn+Q modes, battery limit | Fans, power modes, battery (Vantage replacement) | automatic |
| legiond: fan, CPU and GPU control off (the firmware runs the fans) | Enable legiond (automatic fan profiles) | automatic — only when [ -d /usr/share/legion_linux ] &#124;&#124; [ -d /etc/legion_linux ] |
| PRIME offload tools, Intel Vulkan, nvidia-persistenced off | 3. Graphics: which GPU runs what | automatic |
| GPU widgets don't wake the RTX | GPU widgets that don't wake the RTX | automatic — only when [ -e ~/.local/share/nvstats-service/backend/nvstats_gpu.py ] &#124;&#124; [ -e ~/.local/share/plasma/plasmoids/org.dfuse.hardwaremonitor/contents/scripts/sensors.py ] |
| intel-run (pins an app to the Intel GPU) | intel-run and the Steam menu entry (plumbing for section 3's GPU rules) | automatic |
| Every way of starting Steam goes through steam-gpu | intel-run and the Steam menu entry (plumbing for section 3's GPU rules) | automatic — only when [ -e /usr/share/applications/steam.desktop ] |
| Heroic games pick their GPU when they launch | Heroic: the GPU per game | automatic — only when [ -e ~/.config/heroic/config.json ] |
| Eden (Switch emulator) in the menu, on the GPU rules | Eden (Switch emulator) | automatic — only when [ -e ~/Applications/Eden.AppImage ] |
| Speaker amplifiers run by the kernel (old tas2781-fix removed) | Speakers | automatic — only on kernel 6.18.57 or newer |
| Speakers never go to sleep (no silence after Bluetooth) | Speakers: no sound after switching from Bluetooth | automatic |
| Built-in mic: fan noise removed | Mic: remove fan noise | automatic |
| Dock mic: keyboard and fan noise removed | Bluetooth headset (Galaxy Buds3 Pro) | automatic |
| USB headsets start with their analog mic | Bluetooth headset (Galaxy Buds3 Pro) | automatic |
| Bigger audio buffer for every app (no hiccups in games) | Audio buffer for every app (stops hiccups) | automatic |
| Hardware video decoding and recording on the Intel GPU | Hardware video on the Intel GPU | automatic |
| Firmware updates (fwupd) | Firmware updates | automatic |
| Kup backups | Backups of your files | automatic |
| Printing and scanning | Printing and scanning | automatic |
| Canon UFR II printer driver | Printers | automatic |
| Microsoft fonts for Office documents | Microsoft fonts | automatic |
| OneDrive as a folder (rclone) | OneDrive (if you use it) | optional (unticked) |
| Japanese typing (Fcitx 5 + Mozc) | Japanese typing (Fcitx 5 + Mozc) | automatic |
| Anki starts (software rendering) and plays card audio | Anki | automatic — only when pacman -Q anki &#124;&#124; pacman -Q anki-bin &#124;&#124; pacman -Q anki-qt5 |
| Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton | 6. Gaming | automatic |
| Bigger NVIDIA shader cache | 6. Gaming | automatic |
| Pad Control: the DSX replacement (lightbar, adaptive triggers, Xbox mode, remaps, gyro, game profiles, panel widget) | 6. Gaming | automatic |
| Computer Manager: the Lenovo Vantage replacement (power modes, full-speed fans, charging, overdrive, key locks, touchpad, graphics mode, camera switch, RTX HDMI audio, keyboard filter, Lenovo keys, keyboard lighting, panel widget); removes the old Vantage and its GPU patch | Computer Manager (the Lenovo Vantage replacement) | automatic |
| Fn+F9 opens btop, Fn+F12 opens one calculator | Lenovo Fn keys and on-screen display | automatic |
| Games capped at 60 FPS (Shift+F1: 144, then no cap) | Frame rate cap | automatic |
| The Convergence: Seamless Co-op or Solo picker | Step 7: Choose Seamless Co-op or Solo each launch | optional (unticked) — only when [ -d ~/Games/ConvergenceER ] |
| legion-integrity (is the system intact?) | Integrity check | automatic |
| pacman checks for free space before updating | Config files pacman left as .pacnew | automatic |
| No outdated NVIDIA options at boot | Leftover NVIDIA options after an update | automatic — only when ls /etc/modprobe.d/*.conf |
| Hibernation (32 GiB swapfile, resume from it) | 14. Hibernation | automatic |
| Blu-ray: MakeMKV and VLC | 15. Blu-ray: MakeMKV and VLC | optional (unticked) |
| Waywallen starts at login, on the Intel GPU | 16. Waywallen at login (KDE Plasma) | automatic — only when command -v waywallen |
| Limine re-signs itself after every snapshot (Secure Boot) | 17. Secure Boot (do this last) | automatic — only when pacman -Q sbctl |
| Secure Boot is on | 17. Secure Boot (do this last) | you do it; Computer Manager checks |
| Windows is in the boot menu | Install step 8. Windows in the boot menu (when reinstalling) | you do it; Computer Manager checks — only when [ -n "$WINDOWS_UUID" ] |

<a id="legion-services"></a>
## Custom Legion services (power, audio, GPU)

These are no services of their own any more: [Computer Manager](#computer-manager) does it all, with
one root service and one service in your session, and only on the Legion. Change the settings on its **Automation** page, or in
`/etc/computer-manager/automation.conf` and `~/.config/computer-manager/legion-session.conf`; updates don't touch those files.
Only the drive repair script stays in this repo, in `tools/legion/`, with `__NTFS_UUID__` as a placeholder that Computer Manager
fills in.

| File | Where it goes | What it does |
|---|---|---|
| `power.py` (was `legion-system`) | inside `computer-manager.service`; switch: **Power automation** | Wakes the RTX, sets CPU speed caps and fans per Fn+Q mode (red: the firmware's curve, full speed while the CPU or GPU is at 80 °C or more until both are back at 75 °C), holds the CPU's long-term power cap at 125 W in red on the charger (`RED_PL1`; the replacement motherboard's controller sets 80 W), keeps power-profiles-daemon in step, runs nvidia-powerd only on the charger. Also turns the RTX's HDMI audio on and off with displays plugged into the RTX (`HDMI_AUTO`, signalled by a udev rule), and leaves the fans alone while Computer Manager holds them at full speed |
| also `power.py` (was `legion-power`) | inside `computer-manager.service` | Battery vs charger tuning; stops GPU-polling user services (nvstats) on battery |
| `legion.conf`, `90-computer-manager-legion.hook` | `/etc/modules-load.d`, `/usr/share/libalpm/hooks` | Loads the `legion_laptop` module at boot, and again after a driver update |
| `legion-session` | run by `computer-manager-session`; switch: **Session automation** | Headset switching (Bluetooth, USB dock, HDMI), call mode, speaker wake, weekly update reminder, repairs its own audio configs, restarts Steam on the right GPU when the charger is plugged in or out (`STEAM_WATCH`), runs `gpu-app --auto` when a game or emulator is installed (`MENU_WATCH`) |
| `keyboard-light` | run by `computer-manager-session`; switch: **Lighting effects** | The keyboard's colors and effects, straight over USB; it replaced keyfx and OpenRGB. Looks: `~/.config/computer-manager/keyboard.toml` |
| `gpu-run`, `game-gpu`, `steam-gpu`, `gpu-app` | links in `~/.local/bin` | Start an app on the RTX on the charger, Intel on battery (`gpu-run --which` shows which); `game-gpu` and `steam-gpu` also turn MangoHud on, for games only |
| `ntfs-autofix.sh` | `/usr/local/sbin` | Repairs a dirty NTFS data drive at boot so it still mounts (`--install` sets up its boot service) |

Also needed: `legiond` and `legiond-onresume` from LenovoLegionLinux on (with `fan_control=false`), `legiond-cpuset.timer` off,
`nvidia-powerd` not enabled at boot (Computer Manager starts it on the charger).

Check they're running:

```bash
systemctl status computer-manager                     # active (running)
systemctl --user status computer-manager-session      # active (running)
journalctl -u computer-manager -n 10
journalctl --user -u computer-manager-session -n 10
```

To check Computer Manager's results by hand, `bash ~/.local/src/computer-manager/tools/legion-report > ~/legion-report.txt`
collects the facts behind each step without changing anything (your username is replaced with `<you>`).

<a id="computer-manager"></a>
### Computer Manager (the Lenovo Vantage replacement)

The app this guide belongs to (called Laptop Control until 1.0.0, when Checkup became part of it): a root service
(`computer-manager.service`), an app, a panel widget, and `computerctl` in the terminal. It sets the power mode, full-speed fans, charge limit,
rapid charging, USB charging, display overdrive, Fn lock, Windows key lock, touchpad and graphics mode. CPU speed
per mode is on its Automation page, power limits, fan curve and RTX clocks on its Tuning page.

- It never wakes the RTX to read something. `computerctl check` tests that, value by value (on battery, RTX asleep).
- Full-speed fans only work in Custom mode on this model, so the switch goes there and back again.
- It also has the camera switch, RTX HDMI audio, the keyboard filter and the Lenovo keys, which used to be steps of their
  own. `computerctl transfer` (the step runs it) moves them over with their settings.
- The step removes the hand-installed Lenovo Vantage (`vantaged`, `/usr/lib/vantage`) and its GPU patch. A backup is in
  `/var/lib/computer-manager/`.

## Camera

<a id="webcam"></a>
### Webcam not detected

1. Check the **camera switch** on the right side of the laptop. When it's off, the camera disappears completely.
2. `ls /dev/video*` should list `/dev/video0` (`video1` is metadata).
3. Test with `guvcview`. Only one app can use the camera at a time.

<a id="kcm-webcam"></a>
### Webcam settings page in System Settings

Installed from [kcm-webcam](https://github.com/mrichman45/kcm-webcam). Settings saved with **Apply** are
restored at login and when the camera switch is turned back on, as long as the service is enabled:
```bash
systemctl --user enable --now webcam-settings.service
```
If the page disappears after a big KDE update, run `makepkg -sif` in `~/.local/src/kcm-webcam` (Computer Manager downloads it again if it is missing).

<a id="fn-keys"></a>
### Lenovo Fn keys and on-screen display

**Lenovo keys** in Computer Manager: `legion-fn`, run by `computer-manager-session`, is the Linux counterpart of Lenovo's Windows app **Lenovo Hotkeys**:
the Lenovo keys do what they do on Windows and show Plasma's on-screen display (the volume bubble):

| Keys | What happens |
|---|---|
| Fn+Q | The firmware switches the power mode; the bubble shows it (Quiet blue, Balanced white, Performance red, Custom purple) |
| Fn+R | The built-in screen switches between its highest and lowest refresh rate at the same resolution (`kscreen-doctor`) |
| Fn+Esc | Fn Lock; the bubble shows on or off (`/sys/bus/platform/devices/VPC2004:00/fn_lock`) |
| Fn+PrtSc | Area screenshot with Spectacle, like the Snipping Tool |
| Fn+N | A notification with the model, machine type, serial number and BIOS version |
| Fn+F9 | btop in Konsole (`f9 = "command:konsole -e btop"` under `[fn]` in `~/.config/computer-manager/keyboard.toml`) |
| Fn+F4 | Plasma mutes the microphone; the bubble shows muted or on |
| Fn+F8 | Airplane mode; the bubble shows on or off (`/sys/class/rfkill`) |
| Fn+F10 | Touchpad on/off. The firmware switches it and `legion-fn` sets KDE's own switch to match. Check the firmware's: `sudo grep -i touchpad /sys/kernel/debug/ideapad/status` |
| Caps Lock, Num Lock | A bubble when either changes, read from the keyboard's own lights (`/sys/class/leds/input*::capslock`) |
| Fn+F12 | KCalc, from Plasma's own shortcut. `f12 = "calculator"` would open a second one, so the step sets `f12 = "off"` |

Fn+R, Fn+Esc, Fn+PrtSc and Fn+N arrive on the **Legion WMI hotkeys** input device (scan codes 0x10,
0x02, 0x2d, 0x2a; found with a key test on 2026-12-22). Fn+Space, Fn+F9, Fn+F11 and Fn+F12 belong to Computer Manager's
**keyboard lighting**: one owner per key. The serial number is
root-only by default; Computer Manager's service makes that one value readable at each boot, and its udev rule
gives the logged-in user access to that device and to **Ideapad extra buttons** (Fn+F4 `KEY_MICMUTE`, Fn+F8
`KEY_RFKILL`, Fn+F10 `KEY_TOUCHPAD_ON`/`_OFF`), neither of which carries ordinary typing, so nothing runs as root. Fn+Q sends no key; its mode
change shows in `/sys/firmware/acpi/platform_profile`. Fn+F1 (mute), volume and brightness are standard keys with Plasma's own bubbles. Logs: `journalctl --user -u computer-manager-session`.
The step `fn-keys` only sets Fn+F9 and Fn+F12.

<a id="key-debounce"></a>
### Keyboards that type letters twice

A hardware fault: worn or dirty switches register one press twice. The Logitech G613 does it in Windows too, and
a test on 2026-12-22 caught B coming back 30 ms after it was let go. Cleaning the switch (keyboard off, cap off,
compressed air, 20-30 presses) may cure it; otherwise the switch or keyboard needs replacing.

**Keyboard filter** in Computer Manager hides it on Linux for **every keyboard that gets plugged in or paired**, with nothing to set
up. A root service takes each one over and types through a virtual keyboard, **NAME (filtered)**. A key that comes
back within 45 ms of being let go counts as a bounce. Presses have no added delay, held keys stay held, and
Shift, Ctrl, Alt and Meta aren't filtered. It has no network access and logs only totals per key. If it stops, the
keyboards type unfiltered.

Left alone on purpose:

- the laptop's own keyboard: the keyboard lighting needs to read it (typing glow, Fn+F11, Fn+F12), and the touchpad ignores your
  palm while it is used. Add `"--builtin"` to `debounce.json` (below) if it ever starts doubling
- security keys and barcode scanners, which really type the same character twice within milliseconds. Skip
  another device with `"--skip", "NAME"`

A letter still doubles: `sudo systemctl kill -s USR1 computer-manager-debounce`, then
`journalctl -u computer-manager-debounce -n 20` shows what was dropped and which quick repeats (under 130 ms) were kept;
raise **Filter time** in Computer Manager. Off: the switch there. Plasma's **Bounce keys** doesn't suit this: it measures from one press to
the next, including the time the key is held, so a setting that catches the bounce also swallows real double letters.

One key still doubles because its switch is far gone (the G613's B also repeated after 68-120 ms, as slow as a real
double tap): give that key a longer limit with
`["--key", "B=125"]` in `/var/lib/computer-manager/debounce.json`, then `sudo systemctl restart computer-manager-debounce`. Repeats between 45 and
125 ms are then checked against the spelling dictionaries (`hunspell-en_us`, `hunspell-es_any`, `hunspell-he`):
"rabbit" keeps its bb, "bbird" becomes bird. In passwords and codes a quick "bb" becomes one b, so tap it slowly
there. Digits never get a longer limit, so the 77 in "177" stays.

<a id="webcam-switch"></a>
### Camera switch (in software)

**Camera** in Computer Manager, also in its panel widget, turns the camera off and on. Off works like unplugging the
camera: no app can open it. Off is remembered: a udev rule keeps it off after a reboot and when the camera switch on
the side is flipped, until you turn it back on. It replaced the separate Webcam Switch widget.

- Terminal: `computerctl set camera off`, `computerctl set camera on`. The setting is `/var/lib/webcam-switch/off`.
- While it's off, a USB webcam you plug in is blocked too.
- The camera switch on the side can't be followed (tested 2026-12-22). No driver setting or EC byte records
  its position, and the camera stays on USB; switched off it sends 3 frames, then nothing. Flipping it sends a
  kernel `change` event on `platform-profile`, but key presses (Fn+R and others) send the same event, so a
  pop-up driven by it (`webcam-switch-watch`) fired at random and was withdrawn.

---

## Gaming

<a id="hybrid-gpu"></a>
### Which graphics card a game uses (GPU mode: Auto)

The Intel graphics drives the screen. The [custom services](#legion-services) decide when the RTX is used:
**on the charger, games go to the RTX; on battery, everything stays on Intel** (so the RTX can power down).
- **Steam** always starts through `steam-gpu`, so Proton and other Vulkan games follow that rule by
  themselves. `legion-session` restarts Steam when you plug the charger in or out.
- **Heroic, Eden and newly installed games** are routed the same way (`game-gpu`, `gpu-app`).
- **Shortcuts Steam makes for a game** start plain `steam`, so a game opened that way while Steam was closed ran on Intel, without
  MangoHud (2026-12-24). Computer Manager changes them (since 1.1.4) to `steam-gpu` by itself. A game is on Intel or the overlay is missing: quit
  Steam (**Steam** → **Exit**) and start it again. `MANGOHUD=1` in `cat /proc/(pgrep -xo steam)/environ | tr '\0' '\n' | grep MANGOHUD` is right.
- Anything else (an older OpenGL game, a launcher): start it with `gpu-run <program>`, or in Steam set
  **Properties** → **Launch Options** to `gpu-run %command%`.
- `gpu-run --which` says which GPU it would use right now. To keep everything on Intel even on the
  charger: `echo intel > ~/.config/gpu-mode` (`echo auto > ~/.config/gpu-mode` to go back).

To check while a game is running: `nvidia-smi`. If the game is listed under **Processes**, it's on the NVIDIA card.
Lenovo's automatic GPU switching relies partly on its Windows software; on Linux, Auto behaves like Hybrid.

<a id="anti-cheat"></a>
### Will a game run?

A kernel change never decides this. What blocks games on Linux is **anti-cheat** in some online games
(Valorant, Call of Duty and Battlefield 6, for example). Single-player games almost always work.
Before buying, check the game on [ProtonDB](https://www.protondb.com) and the
[GamingOnLinux anti-cheat list](https://www.gamingonlinux.com/anticheat).

- **007 First Light:** Steam Deck Verified, no anti-cheat, plays fine on CachyOS. Known quirk: the resolution
  may not be saved between sessions; set it again in the game's settings.

<a id="controller"></a>
### PlayStation controller: Pad Control (the DSX replacement)

DSX is Windows-only (it needs Windows controller drivers), so this laptop uses **Pad Control**
([github.com/mrichman45/pad-control](https://github.com/mrichman45/pad-control), its own repo; Computer Manager builds
and installs it from `~/.local/src/pad-control`): a root service
(`pad-control.service`), an app (**Pad Control** in the menu), a panel widget, and `padctl` in the terminal.
It works with the DualSense, DualSense Edge and DualShock 4 (lights and triggers are DualSense-only).
It needs nothing beyond the base system: Python's standard library, the kernel's own interfaces (hidraw, evdev,
uinput, sysfs) and KDE Plasma. The DualSense output reports follow the layout in the kernel's `hid-playstation`
driver, and the app is the panel widget opened as a window (`plasmawindowed org.padcontrol.widget`).

| DSX feature | In Pad Control |
|---|---|
| Several controllers | up to 4 at once, as players 1–4: each gets its player number on the lights, its own lightbar colour (blue, red, green, pink) and its own virtual Xbox controller |
| Connection and battery | panel widget shows every controller's battery (badge: blue = DualSense mode, green = Xbox mode), low-battery notification per player |
| Lightbar | colour, brightness, battery-level colour, off |
| Player LEDs, LED dimming | Lights and mic tab |
| Mic, mic LED, speaker, volume | Lights and mic tab |
| Adaptive triggers | presets (soft … rigid, pistol, rifle, shotgun, bow, automatic, machine gun, galloping, pulse, engine) or custom values per trigger, "Try it now" |
| Rumble/trigger strength | attenuation 0–7 |
| Xbox controller emulation | Xbox 360, Xbox Series or Xbox Elite; the real controller is hidden from games; rumble passes back to the DualSense |
| Remaps, turbo | any button to any button (or nothing), turbo per button with a speed |
| Stick and trigger tuning | deadzone, outer edge, response curve, invert; trigger deadzone; hair triggers |
| Gyro aiming | as the right stick or the mouse; always, while holding L1/L2/R1/R2, while touching the touchpad, or toggled with L3/R3; sensitivity per axis, invert, small-movement filter |
| Touchpad as mouse | Emulation tab |
| Per-game profiles | save the current settings for a running game (Steam AppId or .exe); they switch on while it runs |
| Turn the controller off | widget or app (Bluetooth) |

Terminal: `padctl status`, `padctl mode xb360|xbox-series|xbox-elite|native|toggle`, `padctl lightbar R G B` /
`battery` / `off`, `padctl trigger left|right|both PRESET`, `padctl set KEY VALUE`. `pad-mode xbox` /
`pad-mode dualsense` still work. Settings live in `/etc/pad-control/config.json`.

- **Steam games** don't need Xbox mode: Steam Input already does that, with its own remapping and gyro.
- **Switch modes before starting a game**: a game that's already running keeps the controller it found.
- **Full haptics and the controller's speaker** in games that use them: GE-Proton 11-4 or newer.
- InputPlumber (used by the earlier pad-mode) is turned off, because two programs can't own the controller.

<a id="frame-cap"></a>
### Frame rate cap: 60, or 144 when you want it

Every game is capped at **60 FPS** by MangoHud, which runs in every game (`MANGOHUD=1` in
`~/.config/environment.d/gaming.conf`). Uncapped, the RTX runs flat out and heats the CPU too, because they
share the same heat pipes. A cap keeps the laptop cooler and quieter, and frame times steadier.

- **Shift+F1** in a game switches the cap: 60 → 144 → no cap → 60. Each game starts at 60 again.
- **Shift+F12** shows or hides the overlay.
- The cap is the `fps_limit=60,144,0` line in `~/.config/MangoHud/MangoHud.conf`; the first number is the
  default. Change it there (for example `fps_limit=144,60,0`) and the next game you start uses it.
- A `~/.config/MangoHud/wine-<game>.conf` file replaces these settings for that one game.
- MangoHud only joins programs that draw with Vulkan, so browsers and ordinary apps are left alone. If the
  overlay ever shows up in one, add `blacklist=<program>` to `MangoHud.conf`.
- Computer Manager's **Games capped at 60 FPS** step sets this up after a reinstall and keeps any cap you chose yourself.

<a id="elden-ring"></a>
### Elden Ring: Save Manager that updates itself

`tools/er-save-manager-update` in this repo installs the Linux version of the Elden Ring Save Manager
(Hapfel1/er-save-manager) and keeps it up to date:
```bash
install -Dm755 ~/.local/src/computer-manager/tools/er-save-manager-update ~/.local/bin/er-save-manager-update
er-save-manager-update
```
- Clicking its icon checks for an update first (8 seconds at most), then opens the app.
- Right-click the icon: **Check for updates now**, or **Open previous version** if an update misbehaves.
- `er-save-manager-update --enable-auto` also checks daily. Settings and save backups are never touched.
- FUSE error when it starts: `sudo pacman -S fuse2`.
- The app itself lives in `~/.local/share/er-save-manager` (an older `~/Applications/er-save-manager` is moved there
  automatically the next time the updater runs).
- Computer Manager's **Elden Ring Save Manager updates itself** check installs the updater (and the Save Manager) after a
  reinstall, and keeps the updater script in step with this repo.

**The Convergence mod** keeps its own save file, separate from normal characters, and updates through its
own downloader. Before updating it: back up the Convergence save, and check the mod supports the current
Elden Ring version (its Discord or Nexus page). Never open modded saves in the unmodded game.

---

## Drives

<a id="usb-automount"></a>
### Auto-mount USB drives

```bash
kcmshell6 kcm_device_automounter
```
Tick **On Login** and **On Attach**, Apply, then **reboot** (a KDE bug hides the device list until you do).
Fallback: `sudo pacman -S udisks2 udiskie` and autostart `udiskie`.

The grayed-out **Disks & Cameras** item in System Settings is a category heading, not a broken setting.


<a id="ntfs-usb-autofix"></a>
### USB drives that won't open after Windows

**Symptom:** *wrong fs type, bad option, bad superblock on /dev/sdX1* when opening an NTFS stick, and
`sudo dmesg | tail` says `volume is dirty and "force" flag is not set`.
**Cause:** Windows left its "in use" mark on the drive, because it was pulled out without ejecting (or
the Windows PC shut down with Fast Startup on). Linux won't open a drive with that mark.
**Fix:** automatic. Computer Manager's step *NTFS USB drives open even after Windows* installs a udev rule that
runs `ntfsfix -d` on an NTFS **USB** drive the moment it is plugged in, only if the mark is set.
Internal drives are never touched. By hand: `sudo ntfsfix -d /dev/sdX1` (with the `-d`; without it,
ntfsfix *sets* the mark instead).
This laptop doesn't auto-mount sticks, so the fix is always finished before you click the stick in Dolphin.

`journalctl -u 'ntfs-usb-autofix@*' -n 20` shows what it did. It clears the mark and fixes simple
problems only: a stick pulled out in the middle of a copy can still have a damaged file, which needs
`chkdsk /f` on a Windows PC. Ejecting properly (Safely Remove in Windows, the eject button in Dolphin)
is still the real cure.

---

## Network

<a id="dns"></a>
### "Resolving timed out" and very slow downloads

Check how long a lookup takes: `time getent hosts wikipedia.org` should be well under 100 ms.
`resolvectl status | grep 'DNS Server'` shows which DNS server is in use (e.g. `<router-or-dns-ip>`).

On **airplane Wi-Fi** this is normal: satellite links add about half a second to every lookup.
Don't change DNS settings there (airlines often block outside DNS) and postpone big updates until you land.
Elsewhere: restart the router, or set DNS to `1.1.1.1, 9.9.9.9` in the Wi-Fi connection's IPv4 settings.

<a id="harmless"></a>
### Harmless messages in the system log

- `wpa_supplicant ... nl80211: kernel reports: multicast RX registrations are not supported`:
  Wi-Fi Direct (connecting to printers or phones without a router) isn't supported by the Wi-Fi driver.
  Normal Wi-Fi isn't affected.

<a id="nordvpn"></a>
### NordVPN

```bash
paru -S nordvpn-bin
sudo systemctl enable --now nordvpnd
sudo usermod -aG nordvpn <your-username>     # then log out and back in
nordvpn login
nordvpn connect
```
"Cannot reach System Daemon" (or the app saying "We couldn't connect to NordVPN service") means the service isn't
running, or you aren't in the `nordvpn` group yet: run `sudo groupadd -f nordvpn`, then the `usermod` line above,
and restart. Computer Manager doesn't check NordVPN.
VPNs often don't work on airplane Wi-Fi.

---

<!-- checkup:found:start -->
## Also set up on this laptop (found by Computer Manager)

Computer Manager found these on the laptop and added them to its profile, so **My setup** redoes them after a reinstall. Remove anything you don't want with **Found on this computer** on the My setup page.

**Apps**
```bash
sudo pacman -S --needed bup catgirldownloaderqt-git chntpw claude-desktop cups-browsed dolphin-plugins elisa espeak-ng etcher-bin extra-cmake-modules fcitx5 fcitx5-configtool fcitx5-gtk fcitx5-mozc fcitx5-qt fuse2 gamescope-session-cachyos github-cli gst-plugin-va gst-plugins-base gst-plugins-good guvcview handbrake httpdirfs hunspell-en_us hunspell-es_any hunspell-he innoextract intel-media-driver jdk17-openjdk komikku kup lenovolegionlinux-dkms lib32-gamemode lib32-vulkan-intel libreoffice-fresh-sdk libxml2-legacy mingw-w64-gcc nodejs noise-suppression-for-voice npm nvme-cli nvtop nyancat obs-studio okular papirus-icon-theme plasma-disks plasma-splash-nyarch powertop print-manager python-build python-installer qbittorrent qogir-icon-theme qpdf rustup s-tui sane-airscan skanpage solaar speech-dispatcher turbostat udftools vivaldi vlc-gui-qt vpl-gpu-rt vulkan-intel wit
```

**AUR apps**
```bash
paru -S --needed android-sdk-cmdline-tools-latest
paru -S --needed android-studio
paru -S --needed anydesk-bin
paru -S --needed catgirldownloaderqt-git
paru -S --needed cndrvcups-lb-bin
paru -S --needed galaxybudsclient-bin
paru -S --needed kando-bin
paru -S --needed kde-material-you-colors
paru -S --needed lenovo-logo-changer
paru -S --needed lib32-libxml2-legacy
paru -S --needed libsoup
paru -S --needed makemkv-libaacs
paru -S --needed nordvpn-gui
paru -S --needed nyarch-customize-kde
paru -S --needed open-wallpaper-engine
paru -S --needed pcsx2
paru -S --needed pear-desktop-bin
paru -S --needed plasma-splash-nyarch
paru -S --needed plymouth-theme-nyarch-logo
paru -S --needed rpcs3-bin
paru -S --needed ttf-ms-win11-auto
paru -S --needed ttf-ms-win11-auto-japanese
paru -S --needed ttf-ms-win11-auto-korean
paru -S --needed ttf-ms-win11-auto-other
paru -S --needed ttf-ms-win11-auto-sea
paru -S --needed ttf-ms-win11-auto-thai
paru -S --needed ttf-ms-win11-auto-zh_cn
paru -S --needed ttf-ms-win11-auto-zh_tw
paru -S --needed waywallen
paru -S --needed whatauri-git
```

**Flatpak apps**
```bash
flatpak install -y flathub info.cemu.Cemu
flatpak install -y flathub org.vinegarhq.Sober
```

**Removed after installing**
```bash
sudo pacman -Rns alsa-tools noisetorch
```

**Services**
```bash
sudo systemctl enable --now computer-manager.service
sudo systemctl enable --now cups-browsed.service
```

**Groups** (log out and back in afterwards)
```bash
sudo usermod -aG nopasswdlogin <your-username>
```

**By hand**
- network-share-cifs
<!-- checkup:found:end -->

---

## Fix log

Entries below are added automatically by Computer Manager when a problem it found has been fixed.

<!-- checkup:fix-log -->

### 2026-12-24 · Lenovo Legion i9 · Speaker amplifiers
- **Problem:** The speaker fix isn't installed (without it, the speakers may be silent or quiet).
- **Fix:** Installed the Legion speaker fix (tas2781-fix)
- **More:** [Speaker amplifiers](#speakers)



### 2026-12-16 · Lenovo Legion i9 · Legion services (power, audio, GPU)
- **Problem:** Not installed: legion-red-limits, legion-red-limits.service, steam-power-watch, steam-power-watch.service; your services off: steam-power-watch.service. 2 other file(s) were edited on this laptop and are left alone.
- **Fix:** Fixed outside Checkup
- **More:** [Legion services (power, audio, GPU)](#legion-services)



### 2026-12-16 · Lenovo Legion i9 · System up to date
- **Problem:** 20 updates available.
- **Fix:** Updated the system
- **More:** [System up to date](#reading-an-update-list)



### 2026-12-16 · Lenovo Legion i9 · Legion services (power, audio, GPU)
- **Problem:** Edited on this laptop since the repo copy: legion-power, legion-session, gpu-run, game-gpu, steam-gpu. Save them to the repo so a reinstall gets these versions.
- **Fix:** Saved this laptop's Legion services to the repo
- **More:** [Legion services (power, audio, GPU)](#legion-services)



### 2026-12-16 · Lenovo Legion i9 · Bigger NVIDIA shader cache
- **Problem:** NVIDIA's shader cache is at its small default (zz-shader-cache.conf is missing)
- **Fix:** Bigger NVIDIA shader cache
- **More:** [Bigger NVIDIA shader cache](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-16 · Lenovo Legion i9 · Games capped at 60 FPS (Shift+F1: 144, then no cap)
- **Problem:** MangoHud doesn't start with every game, so no cap applies
- **Fix:** Fixed outside Checkup
- **More:** [Games capped at 60 FPS (Shift+F1: 144, then no cap)](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-04 · Lenovo Legion i9 · Japanese typing (Fcitx 5 + Mozc)
- **Problem:** Done, and this laptop has settings the repo doesn't: ~/.config/fcitx5/profile.
- **Fix:** Saved japanese typing (fcitx 5 + mozc) settings to the repo
- **More:** [Japanese typing (Fcitx 5 + Mozc)](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-04 · Lenovo Legion i9 · System up to date
- **Problem:** 1 updates available.
- **Fix:** Fixed outside Checkup
- **More:** [System up to date](#reading-an-update-list)



### 2026-11-25 · Lenovo Legion i9 · System up to date
- **Problem:** 58 updates available.
- **Fix:** Fixed outside Checkup
- **More:** [System up to date](#reading-an-update-list)

### 2026-11-25 · Lenovo Legion i9 · Secure Boot files signed
- **Problem:** Not signed (the laptop won't boot them): /boot/EFI/Microsoft/Boot/lt-LT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/cs-CZ/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/bootmgfw.efi, /boot/EFI/Microsoft/Boot/bootmgr.efi, /boot/EFI/Microsoft/Boot/en-GB/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/es-MX/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_10df.dll, /boot/EFI/Microsoft/Boot/kd_02_1137.dll, /boot/EFI/Microsoft/Boot/sr-Latn-RS/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/de-DE/memtest.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hr-HR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ko-KR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/memtest.efi.mui, /boot/EFI/Microsoft/Boot/lv-LV/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/lv-LV/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-TW/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/cs-CZ/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/de-DE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/bg-BG/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/en-US/memtest.efi.mui, /boot/EFI/Microsoft/Boot/fr-CA/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sk-SK/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sl-SI/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/memtest.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/uk-UA/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ro-RO/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/en-GB/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hr-HR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ko-KR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/bg-BG/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/es-MX/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-TW/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/memtest.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_1af4.dll, /boot/EFI/Microsoft/Boot/pl-PL/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/qps-plocm/memtest.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/memtest.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/memtest.efi.mui, /boot/EFI/Microsoft/Boot/kd_0C_8086.dll, /boot/EFI/Microsoft/Boot/zh-TW/memtest.efi.mui, /boot/EFI/Microsoft/Boot/sk-SK/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_15ad.dll, /boot/EFI/Microsoft/Boot/nb-NO/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pl-PL/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pl-PL/memtest.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_8086.dll, /boot/EFI/Microsoft/Boot/lt-LT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/memtest.efi.mui, /boot/EFI/Microsoft/Boot/et-EE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_1d0f.dll, /boot/EFI/Microsoft/Boot/kdstub.dll, /boot/EFI/Microsoft/Boot/memtest.efi, /boot/EFI/Microsoft/Boot/sl-SI/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/nb-NO/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/en-US/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/SecureBootRecovery.efi, /boot/EFI/Microsoft/Boot/kd_02_1414.dll, /boot/EFI/Microsoft/Boot/nb-NO/memtest.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_14e4.dll, /boot/EFI/Microsoft/Boot/kd_02_19a2.dll, /boot/EFI/Microsoft/Boot/kd_07_1415.dll, /boot/EFI/Microsoft/Boot/ro-RO/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sr-Latn-RS/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/en-US/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/cs-CZ/memtest.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/memtest.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/memtest.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_10ec.dll, /boot/EFI/Microsoft/Boot/kd_02_15b3.dll, /boot/EFI/Microsoft/Boot/ko-KR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/memtest.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fr-CA/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/memtest.efi.mui, /boot/EFI/Microsoft/Boot/qps-ploc/memtest.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/et-EE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/kdnet_uart16550.dll, /boot/EFI/Microsoft/Boot/de-DE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_1969.dll, /boot/EFI/Microsoft/Boot/uk-UA/bootmgr.efi.mui
- **Fix:** Signed the unsigned boot files with sbctl
- **More:** [Secure Boot files signed](#secure-boot)

### 2026-11-25 · Lenovo Legion i9 · AUR packages you fixed yourself
- **Problem:** Update available, with your fixes kept — kando-bin: the AUR updated its build script.
- **Fix:** Fixed outside Checkup
- **More:** [AUR packages you fixed yourself](#updates-and-packages)



### 2026-11-23 · Lenovo Legion i9 · Blu-ray: MakeMKV and VLC
- **Problem:** Missing: makemkv-bluray.conf
- **Fix:** Blu-ray: MakeMKV and VLC
- **More:** [Blu-ray: MakeMKV and VLC](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Bigger NVIDIA shader cache
- **Problem:** NVIDIA's shader cache is at its small default
- **Fix:** Bigger NVIDIA shader cache
- **More:** [Bigger NVIDIA shader cache](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · USB headsets start with their analog mic
- **Problem:** Your 51-usb-headset-analog-mic.conf is different from the guide's; it's left as it is.
- **Fix:** Saved this laptop's 51-usb-headset-analog-mic.conf to the repo
- **More:** [USB headsets start with their analog mic](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Printing and scanning
- **Problem:** Missing packages: cups-browsed sane-airscan skanpage
- **Fix:** Printing and scanning
- **More:** [Printing and scanning](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · legiond: fan presets on, its CPU and GPU control off
- **Problem:** Done, and this laptop has settings the repo doesn't: /etc/legion_linux/balanced-ac.yaml, /etc/legion_linux/balanced-battery.yaml, /etc/legion_linux/balanced-performance-ac.yaml, /etc/legion_linux/balanced-performance-battery.yaml ….
- **Fix:** Saved legiond: fan presets on, its cpu and gpu control off settings to the repo
- **More:** [legiond: fan presets on, its CPU and GPU control off](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Kup backups
- **Problem:** Missing packages: kup bup
- **Fix:** Kup backups
- **More:** [Kup backups](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Speakers never go to sleep (no silence after Bluetooth)
- **Problem:** Missing: 51-no-suspend.conf
- **Fix:** Speakers never go to sleep (no silence after Bluetooth)
- **More:** [Speakers never go to sleep (no silence after Bluetooth)](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Drive health warnings, monthly scrub, and trim done once
- **Problem:** Unused theme still installed: cachyos-emerald-kde-theme-git
- **Fix:** Drive health warnings, monthly scrub, and trim done once
- **More:** [Drive health warnings, monthly scrub, and trim done once](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Base packages the later sections rely on
- **Problem:** Not switched on: power-profiles-daemon
- **Fix:** Fixed outside Checkup
- **More:** [Base packages the later sections rely on](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · First-boot checks: multilib, firewall, snapshots, fish
- **Problem:** Your shell isn't fish
- **Fix:** Fixed outside Checkup
- **More:** [First-boot checks: multilib, firewall, snapshots, fish](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · RTX HDMI audio switch (lets the RTX power down)
- **Problem:** Missing: rtx-hdmi-audio
- **Fix:** Fixed outside Checkup
- **More:** [RTX HDMI audio switch (lets the RTX power down)](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · intel-run (pins an app to the Intel GPU)
- **Problem:** Your intel-run is different from the guide's; it's left as it is.
- **Fix:** Fixed outside Checkup
- **More:** [intel-run (pins an app to the Intel GPU)](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · Built-in mic: fan noise removed
- **Problem:** Your 99-noise-cancel.conf is different from the guide's; it's left as it is.
- **Fix:** Fixed outside Checkup
- **More:** [Built-in mic: fan noise removed](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · Dock mic: keyboard and fan noise removed
- **Problem:** Your 98-dock-mic.conf is different from the guide's; it's left as it is.
- **Fix:** Fixed outside Checkup
- **More:** [Dock mic: keyboard and fan noise removed](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton
- **Problem:** Missing packages: proton-ge-custom-bin
- **Fix:** Fixed outside Checkup
- **More:** [Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton](#set-up-this-laptop-the-guide-s-steps)

### 2026-11-23 · Lenovo Legion i9 · Hibernation (32 GiB swapfile, resume from it)
- **Problem:** Sleep-then-hibernate has no delay set
- **Fix:** Fixed outside Checkup
- **More:** [Hibernation (32 GiB swapfile, resume from it)](#set-up-this-laptop-the-guide-s-steps)



### 2026-11-23 · Lenovo Legion i9 · System up to date
- **Problem:** 1 updates available.
- **Fix:** Fixed outside Checkup
- **More:** [System up to date](#reading-an-update-list)



### 2026-11-23 · Lenovo Legion i9 · Legion services (power, audio, GPU)
- **Problem:** Edited on this laptop since the repo copy: legion-system, legion-power, legion-session. Save them to the repo so a reinstall gets these versions.
- **Fix:** Saved this laptop's Legion services to the repo
- **More:** [Legion services (power, audio, GPU)](#legion-services)



### 2026-11-23 · Lenovo Legion i9 · Apps and settings found on this laptop
- **Problem:** AUR apps not installed: er-save-manager.
- **Fix:** Fixed outside Checkup
- **More:** [Apps and settings found on this laptop](#also-set-up-on-this-laptop-found-by-checkup)



### 2026-11-23 · Lenovo Legion i9 · System up to date
- **Problem:** Couldn't reach the package servers to check for updates.
- **Fix:** Fixed outside Checkup
- **More:** [System up to date](#reading-an-update-list)



### 2026-11-21 · Lenovo Legion i9 · System up to date
- **Problem:** 4 updates available (including the kernel or NVIDIA driver).
- **Fix:** Updated the system
- **More:** [System up to date](#reading-an-update-list)



### 2026-11-21 · Lenovo Legion i9 · fastfetch greeting in fish
- **Problem:** Fastfetch isn't set to run when a terminal opens.
- **Fix:** Repaired the fastfetch greeting in fish
- **More:** [fastfetch greeting in fish](#fastfetch)



### 2026-11-21 · Lenovo Legion i9 · Secure Boot files signed
- **Problem:** Not signed (the laptop won't boot them): /boot/EFI/BOOT/BOOTX64.EFI, /boot/EFI/Microsoft/Boot/Resources/bootres.dll, /boot/EFI/Microsoft/Boot/Resources/en-US/bootres.dll.mui, /boot/EFI/Microsoft/Boot/SecureBootRecovery.efi, /boot/EFI/Microsoft/Boot/bg-BG/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/bg-BG/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/bootmgfw.efi, /boot/EFI/Microsoft/Boot/bootmgr.efi, /boot/EFI/Microsoft/Boot/cs-CZ/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/cs-CZ/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/cs-CZ/memtest.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/da-DK/memtest.efi.mui, /boot/EFI/Microsoft/Boot/de-DE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/de-DE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/de-DE/memtest.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/el-GR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/en-GB/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/en-GB/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/en-US/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/en-US/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/en-US/memtest.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/es-ES/memtest.efi.mui, /boot/EFI/Microsoft/Boot/es-MX/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/es-MX/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/et-EE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/et-EE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fi-FI/memtest.efi.mui, /boot/EFI/Microsoft/Boot/fr-CA/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fr-CA/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/fr-FR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/hr-HR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/hr-HR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/hu-HU/memtest.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/it-IT/memtest.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ja-JP/memtest.efi.mui, /boot/EFI/Microsoft/Boot/kd_02_10df.dll, /boot/EFI/Microsoft/Boot/kd_02_10ec.dll, /boot/EFI/Microsoft/Boot/kd_02_1137.dll, /boot/EFI/Microsoft/Boot/kd_02_1414.dll, /boot/EFI/Microsoft/Boot/kd_02_14e4.dll, /boot/EFI/Microsoft/Boot/kd_02_15ad.dll, /boot/EFI/Microsoft/Boot/kd_02_15b3.dll, /boot/EFI/Microsoft/Boot/kd_02_1969.dll, /boot/EFI/Microsoft/Boot/kd_02_19a2.dll, /boot/EFI/Microsoft/Boot/kd_02_1af4.dll, /boot/EFI/Microsoft/Boot/kd_02_1d0f.dll, /boot/EFI/Microsoft/Boot/kd_02_8086.dll, /boot/EFI/Microsoft/Boot/kd_07_1415.dll, /boot/EFI/Microsoft/Boot/kd_0C_8086.dll, /boot/EFI/Microsoft/Boot/kdnet_uart16550.dll, /boot/EFI/Microsoft/Boot/kdstub.dll, /boot/EFI/Microsoft/Boot/ko-KR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ko-KR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ko-KR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/lt-LT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/lt-LT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/lv-LV/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/lv-LV/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/memtest.efi, /boot/EFI/Microsoft/Boot/nb-NO/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/nb-NO/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/nb-NO/memtest.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/nl-NL/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pl-PL/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/pl-PL/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pl-PL/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pt-BR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/pt-PT/memtest.efi.mui, /boot/EFI/Microsoft/Boot/qps-ploc/memtest.efi.mui, /boot/EFI/Microsoft/Boot/qps-plocm/memtest.efi.mui, /boot/EFI/Microsoft/Boot/ro-RO/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ro-RO/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/ru-RU/memtest.efi.mui, /boot/EFI/Microsoft/Boot/sk-SK/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sk-SK/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/sl-SI/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sl-SI/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/sr-Latn-RS/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sr-Latn-RS/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/sv-SE/memtest.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/tr-TR/memtest.efi.mui, /boot/EFI/Microsoft/Boot/uk-UA/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/uk-UA/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/zh-CN/memtest.efi.mui, /boot/EFI/Microsoft/Boot/zh-TW/bootmgfw.efi.mui, /boot/EFI/Microsoft/Boot/zh-TW/bootmgr.efi.mui, /boot/EFI/Microsoft/Boot/zh-TW/memtest.efi.mui
- **Fix:** Signed the unsigned boot files with sbctl
- **More:** [Secure Boot files signed](#secure-boot)


