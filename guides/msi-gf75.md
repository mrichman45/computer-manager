# MSI GF75 Thin: Linux guide

| | |
|---|---|
| **Hardware** | MSI GF75 Thin 10SCXR: Intel 10th-gen Core (i5-10300H or i7-10750H), NVIDIA GTX 1650 with switchable graphics (Optimus), Intel Wi-Fi 6 AX201, Realtek gigabit Ethernet |
| **System** | CachyOS, KDE Plasma 6 |
| **Computer Manager profile** | `msi-gf75` in [`machines.json`](../machines.json) |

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
## Hardware notes

- **Graphics:** the GTX 1650 is a laptop GPU that works alongside the Intel graphics. Install the NVIDIA
  driver with CachyOS Hello's hardware detection (or `sudo chwd -a`). Apps run on the Intel graphics
  unless started on the NVIDIA card; Steam and most games choose it automatically.
- **Touchpad:** the Arch wiki lists touchpad support on the GF75 Thin 10SC as only partial. If gestures or
  tapping misbehave, check System Settings → Touchpad first.
- **BIOS:** press F2 at startup.
- **Memory:** often 8 GB in a single stick. The stability test's RAM check uses part of the free memory.

---

<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this laptop: the guide's steps

Every setup section of the full guide is a step in `steps/msi-gf75/`: a test that says whether it's done,
and the commands that do it. **My setup** runs every step that isn't done, with one password
prompt; steps already done are skipped. A file changed on this laptop is never overwritten: Computer Manager
offers to save that version to the repo instead, with usernames, drive IDs and the home network
replaced by placeholders. Optional steps start unticked; `computerctl apply --optional` includes them.

Not automated, because they happen outside CachyOS or inside another app: the installer itself (sections 1–2), the BIOS settings, Steam and Heroic settings inside the apps, adding the Game GPU widget to the panel, Waywallen's own settings, the lib32-v4l-utils workaround, and Secure Boot's Setup Mode and key enrolment (section 9).
Computer Manager still tests the ones it can and says what to do.

| Step | Guide section | How |
|---|---|---|
| First-boot checks: multilib, firewall, snapshots, fish | 2. Installing CachyOS | automatic |
| The computer has its own name | 2. Installing CachyOS | you do it; Computer Manager checks |
| Control this laptop from another computer over SSH | Optional: control this laptop from another computer over SSH | optional (unticked) |
| Run apps on the GTX 1650 (switcheroo-control, prime-run) | Set up switcheroo-control ("Run using dedicated graphics card") | automatic |
| Built-in mic: fan noise removed | Mic: static and fan noise | automatic |
| Bluetooth calls without static (mSBC off) | Headsets (Bluetooth earbuds, USB, laptop jacks) | automatic |
| Bigger audio buffer for every app (no hiccups in games) | Audio buffer for every app (stops hiccups) | automatic |
| NTFS flash drives: repair tools and fallback driver | NTFS flash drives (read and write) | automatic |
| MSI fan, power and battery driver (full msi-ec, built for this laptop) | Fans, power modes, battery (MSI Center replacement) | automatic |
| Computer Manager: the MSI Center replacement (power modes, Cooler Boost, charge limit, camera, keyboard light, speaker tuning, panel widget) | Fans, power modes, battery (MSI Center replacement) | automatic |
| MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire) | Speaker tuning (from MSI's Nahimic) | optional (unticked) |
| Built-in mic without static (its volume starts far too high) | Mic: static and fan noise | automatic |
| Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton | 4. Gaming | automatic |
| Bigger NVIDIA shader cache | 4. Gaming | automatic |
| Game GPU switcher (Meta+Alt+G: auto, Intel, NVIDIA) | Pick the GPU per game (Game GPU switcher) | automatic |
| Game GPU widget for the panel | Pick the GPU per game (Game GPU switcher) | automatic |
| Heroic games follow the Game GPU mode | Pick the GPU per game (Game GPU switcher) | automatic — only when [ -e ~/.config/heroic/config.json ] |
| msi-session: headset switching, call mode, weekly update reminder | 7. Background service and weekly updates | automatic |
| Waywallen live wallpapers | 6. Waywallen live wallpapers (KDE Plasma) | optional (unticked) |
| Hardware video decoding and recording on the Intel GPU | Hardware video on the Intel GPU | automatic |
| Firmware updates (fwupd) | Firmware updates | automatic |
| Kup backups | Backups of your files | automatic |
| Printing and scanning | Printing and scanning | automatic |
| Microsoft fonts for Office documents | Microsoft fonts | automatic |
| OneDrive as a folder (rclone) | OneDrive (if you use it) | optional (unticked) |
| Webcam Switch: turn the camera on and off from the panel (stays off after a reboot) | Webcam Switch (software camera switch) | optional (unticked) |
| Hibernation (16 GiB swapfile, resume from it) | 10. Hibernation | automatic |
| Limine re-signs itself after every snapshot (Secure Boot) | 9. Secure Boot (do this last) | automatic — only when pacman -Q sbctl |
| Secure Boot is on | 9. Secure Boot (do this last) | you do it; Computer Manager checks |
| Everyday apps: LibreOffice, Discord, Spotify | 12. Everyday apps | automatic |
| Google Chrome | Chrome | automatic |
| OnlyOffice (for documents that must look exactly like Word) | Word processor | optional (unticked) |
| KNotes sticky notes in their own window | Sticky notes | optional (unticked) |
| Keyboard filter: no more double letters from worn switches, on any keyboard you connect | Keyboards that type letters twice | automatic |
| HyprKWin (Hyprland-style tiling on KDE) | Optional: HyprKWin tiling | optional (unticked) |

<a id="hyprkwin"></a>
## Optional: HyprKWin tiling

[HyprKWin](https://github.com/mrichman45/hyprkwin) brings Hyprland's tiling, keys and animations to KDE Plasma. Windows arrange
themselves side by side, and the panel, launcher and System Settings stay KDE's. It installs only into your home folder.

**Install it:** on **My setup**, tick **HyprKWin (Hyprland-style tiling on KDE)** and apply. Or in a terminal:

```fish
git clone https://github.com/mrichman45/hyprkwin ~/hyprkwin-src
cd ~/hyprkwin-src; and ./install.sh --off
```

Either way Hyprland mode starts **off**, so nothing changes yet.

**Turn it on:** open **HyprKWin** from the app menu, or run `hyprkwin on`. Then log out and back in right away, before changing
anything else, or KDE can put its old shortcuts back.
It saves every KDE setting it changes, and `hyprkwin off` puts them back. Log out and in after that too.

| Keys | What they do |
|---|---|
| Super + arrows | Go to the window in that direction |
| Super + Shift + arrows | Move the window |
| Super + 1 to 9, 0 | Go to workspace 1 to 10; with Shift, send the window there |
| Super + Q | Terminal |
| Super + R | Launcher |
| Super + C | Close the window |
| Super + V | Float or tile the window |
| Super + F | Fullscreen |
| Super + S | Scratchpad; with Shift, send the window there |
| Super + T | Tiling on or off for this desktop |
| Super + Shift + G | Every key, searchable |

- **Games:** desktop 2 is the gaming desktop. It stays normal KDE without tiling, also after a restart. Pick another with
  `hyprkwin gaming-desktop 3`, or `none` to tile them all.
- **Game GPU switcher:** Meta+Alt+G keeps working; HyprKWin always leaves that key alone. To protect other keys of your own, list them
  one per line in `~/.config/hyprkwin/keep.conf`.
- **A key stopped working:** `hyprkwin refresh` sets the keys again, and `hyprkwin check` lists the ones that clash.
- **Update:** `cd ~/hyprkwin-src; and git pull; and ./install.sh`, then log out and back in.
- **Remove:** `hyprkwin uninstall`. KDE's settings go back to how they were.

## Optional: the Nyarch look

Nyarch Linux's anime look, ported to KDE Plasma: its Customize app, wallpapers, boot menu art,
boot and login splashes, launcher icon, icons in the accent colour, fastfetch logo and its apps.
It isn't part of Computer Manager; everything is in [`alternatives/nyarch-kde/`](../alternatives/nyarch-kde/),
and every piece has an undo. Do it after the rest of this guide, Secure Boot included: the boot
pieces re-sign Limine themselves.

**This laptop:** the Intel graphics always drives the screen (the GTX 1650 has no switch to take it
over), so the boot splash script loads the Intel driver early by itself, or the splash only shows
at shutdown. The boot menu art is cropped to the screen's own resolution automatically.

1. Update the repo and install what the pieces use (`paru` also fetches the AUR one,
   kde-material-you-colors):
   ```bash
   cd ~/.local/src/computer-manager && git pull
   paru -S --needed kde-material-you-colors kdeplasma-addons noto-fonts-cjk komikku nyancat haruna
   ```
2. **Nyarch Customize** (panel layouts, effects, accent colours, desktop icons):
   ```bash
   cd ~/.local/src/computer-manager/alternatives/nyarch-kde/customize && makepkg -si
   ```
   Open it from the app menu. Every layout change is backed up first; **Restore** brings the old
   panels back. On **Colours**, turn on wallpaper colours (the icons and terminal below follow them).
3. **Wallpapers, launcher icon, fastfetch logo, accent icons, anime player extras.** Run these as
   yourself, not with sudo:
   ```bash
   cd ~/.local/src/computer-manager/alternatives/nyarch-kde/extras
   ./nyarch-extras.sh wallpapers on   # five wallpapers in ~/Pictures/Nyarch
   ./nyarch-extras.sh launcher on     # Nyarch's mascot on the app launcher
   ./nyarch-extras.sh fastfetch on    # Nyarch's logo in the terminal greeting; your info stays
   ./nyarch-extras.sh icons on        # icons recoloured to the accent colour on every change
   ./nyarch-extras.sh anime on        # Haruna: Alt+1/2/3 upscale anime, Alt+0 off, Alt+Right skip 90 s
   ```
   Close Haruna before `anime on`. Pick a wallpaper: right-click the desktop → **Desktop and
   Wallpaper** → **Add** → `~/Pictures/Nyarch`.
4. **Terminal look:** with Alacritty, `./nyarch-extras.sh terminal on` makes it see-through with
   wallpaper colours. Konsole needs nothing: KDE Material You Colors themes it already.
5. **Catgirl Downloader and Nyarch Tour** (Nyarch's own KDE apps):
   ```bash
   cd ~/.local/src/computer-manager/alternatives/nyarch-kde/catgirl-downloader && makepkg -si
   cd ../nyarch-tour && makepkg -si
   ```
6. **Login screen background:** System Settings → search **Login Screen** → set the background to
   `~/Pictures/Nyarch/nyarch-acchan.png` (or another), **Apply**, enter the password.
7. **Login splash** (shows for a moment after logging in):
   ```bash
   cd ~/.local/src/computer-manager/alternatives/nyarch-kde/plymouth && makepkg -si   # needed first: its pictures
   cd ../plasma-splash && makepkg -si
   ```
   System Settings → **Splash Screen** → **Nyarch**. It also appears under **Global Theme**; don't
   apply it there (that resets colours and icons to Breeze).
8. **Boot menu art and boot splash.** Look at each preview before applying:
   ```bash
   cd ~/.local/src/computer-manager/alternatives/nyarch-kde/limine
   ./nyarch-limine.sh preview
   ./nyarch-limine.sh apply
   cd ../plymouth
   ./nyarch-plymouth.sh preview     # "Screen driver: i915 (will be loaded early)" is expected here
   ./nyarch-plymouth.sh apply
   ```
   Apply only if each preview ends with "Secure Boot: yes   config enrollment: yes" (or "no / no"
   before Secure Boot is set up). Each `apply` must finish with **Done**; anything with `!!` or
   "Don't reboot" means don't reboot. Then reboot.

**If it won't boot after step 8:** F2 at the MSI logo → Secure Boot off → boot →
`./nyarch-plymouth.sh undo` (in `plymouth/`) and `./nyarch-limine.sh undo` (in `limine/`) →
Secure Boot back on.

**Undo anything:** each script takes `off` or `undo` (`./nyarch-extras.sh status` shows what's on);
packages come off with `sudo pacman -R <name>`. Details for every piece are in
[`alternatives/nyarch-kde/README.md`](../alternatives/nyarch-kde/README.md).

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

---

## Gaming

<a id="hybrid-gpu"></a>
### Which graphics card a game uses

The Intel graphics drives the screen, and the GTX 1650 wakes up when a program asks for it.
- **Most Steam games (through Proton) pick the NVIDIA card by themselves.**
- Some programs (older OpenGL games, launchers, emulators) stay on the Intel graphics. Start those with
  `prime-run`: in Steam, right-click the game → **Properties** → **Launch Options**: `prime-run %command%`

To check while a game is running: `nvidia-smi`. If the game is listed under **Processes**, it's on the NVIDIA card.

<a id="anti-cheat"></a>
### Will a game run?

A kernel change never decides this. What blocks games on Linux is **anti-cheat** in some online games
(Valorant, Call of Duty and Battlefield 6, for example). Single-player games almost always work.
Before buying, check the game on [ProtonDB](https://www.protondb.com) and the
[GamingOnLinux anti-cheat list](https://www.gamingonlinux.com/anticheat).
The GTX 1650 is an entry-level card: check a game's minimum requirements too.

<a id="mangohud"></a>
### Showing frame rate and temperatures in a game (MangoHud)

MangoHud draws a small overlay in the game with frame rate, CPU and GPU temperatures, and power use.

1. Install it: `sudo pacman -S mangohud lib32-mangohud`
2. In Steam, right-click the game → **Properties** → **Launch Options**, and enter: `mangohud %command%`
3. Show or hide the overlay with **Right Shift + F12**. This key works the same whether game mode is on or off. It's listed in the MangoHud entry of [HyprKWin's keybinding glossary](#hyprkwin) (Super + Shift + G), the single glossary for this project's keys.

The overlay doesn't change the game's frame cap, so it's safe to leave on while you test.

---

## Camera

<a id="webcam-switch"></a>
### Webcam Switch (software camera switch)

A panel widget that turns the camera off and on with one click (step `webcam-switch`, optional). Off works
like unplugging the camera: no app can open it. Off is remembered: a udev rule keeps the camera off after
a reboot, until you click it back on. Icon: green dot = on, red slash = off, faded = no camera.

- Add it: right-click the panel, **Add Widgets**, **Webcam Switch**.
- Terminal: `webcam status`, `sudo webcam off`, `sudo webcam on`.
- Files: `/usr/local/bin/webcam`, `/etc/udev/rules.d/90-webcam-switch.rules`, `/etc/sudoers.d/webcam`
  (lets the widget switch without a password), and the setting `/var/lib/webcam-switch/off`.
- While it's off, a USB webcam you plug in is blocked too.

---

<a id="msi-ec"></a>
## Fans, power modes, battery (MSI Center replacement)

The kernel's own `msi-ec` driver only knows a few laptops and refuses this one (board MS-17F4), so nothing
appeared. Step `msi-ec` installs the full driver
([msi-ec](https://github.com/BeardOverflow/msi-ec) 0.19), which lists this board's firmware (`17F4EMS1.1xx`).
The source is in this repo, not the AUR, and DKMS rebuilds it after every kernel update. Restart once afterwards.

Everything is in `/sys/devices/platform/msi-ec/`:

| File | Does |
|---|---|
| `fw_version` | shows the EC firmware (first thing to check) |
| `fan_mode` | `auto`, `basic`, `advanced` |
| `cooler_boost` | `on` = fans at full speed |
| `shift_mode` | `eco`, `comfort`, `sport`, `turbo` |
| `cpu/realtime_fan_speed`, `gpu/realtime_fan_speed` | fan speed in RPM |
| `webcam_block` | `on` = camera blocked |

```bash
cat /sys/devices/platform/msi-ec/fw_version
echo on | sudo tee /sys/devices/platform/msi-ec/cooler_boost
```

**Computer Manager** (step `computer-manager`) has all of this in the app and a panel
widget: right-click the panel, **Add Widgets**, **Computer Manager**. In a terminal: `computerctl status`, `computerctl mode quiet`,
`computerctl set fan_full on`, `computerctl charge-level 60`. It replaces MControlCenter. **Not covered:** custom fan curves. On a kernel that only accepts signed modules
(`linux-cachyos-eac`) the driver can't load; start the normal kernel to use it.

**It doesn't load:** `sudo dmesg | grep msi_ec`. "Not supported" means the EC firmware has another name than expected.
**Undo:** `sudo dkms remove -m msi-ec -v 0.19 --all; sudo rm -rf /usr/src/msi-ec-0.19 /etc/modules-load.d/msi-ec.conf`, restart.

---

<a id="mic"></a>
## Mic: static and fan noise

**Static:** the built-in mic starts at 100%, which is +60 dB on this laptop, so even a quiet room distorts. At 20% the extra boost is off
and it's clean (measured 2026-12-28: 5% of the recording cut off at 40%, nothing at 22%). My setup sets it to 20%; headsets keep their own level.

- **Set it by hand:** `wpctl set-volume @DEFAULT_AUDIO_SOURCE@ 20%`. Too quiet: 25%. Don't go above 30%.
- **Hear yourself:** `timeout 6 pw-record ~/mic-test.wav; pw-play ~/mic-test.wav`
- **Discord:** turn Automatic Gain Control off, or it can turn the mic back up.

**Fan noise:** a noise filter (RNNoise) removes it for every app. To switch it off, rename `99-noise-cancel.conf` in
`~/.config/pipewire/pipewire.conf.d` to `99-noise-cancel.conf.off`; the background service puts it back if it's only deleted. Then run
`systemctl --user restart pipewire pipewire-pulse wireplumber` and reopen Discord.

<a id="speaker-tuning"></a>
## Speaker tuning (from MSI's Nahimic)

On Windows, Nahimic corrects this model's speakers: it removes bass they can't play (below about 80 Hz), pulls down a
peak around 1 kHz by 10 dB and lifts the treble. Step `speaker-tuning` (optional) reads that same filter out of MSI's
download and lets PipeWire run it. MSI's files stay on the laptop; this repo only has the reader.

1. In Computer Manager, on **My setup**, tick **MSI's own speaker tuning** and apply it. It downloads the file from MSI (7 MB) and checks it.
2. If MSI's server doesn't answer: get **Nahimic driver** 1.6.3.0 yourself, under **Driver** → **Audio** on the
   [GF75 Thin 10SCXR support page](https://www.msi.com/Laptop/GF75-Thin-10SCXR/support?sub_product=GF75-Thin-10SCXR#driver). Leave it zipped in Downloads, then apply again.
3. Compare: `msi-speaker-tuning off`, then `msi-speaker-tuning on`. `msi-speaker-tuning status` says what it's doing.

It only works on the built-in speakers. The headphone jack shares their sound card, so a small background service
switches the filter off while headphones are plugged in. Sound is up to 6 dB quieter at the same volume setting, which
keeps the lifted treble from distorting. Nahimic's surround and "sound tracker" effects aren't included.

---

<a id="windows-drivers"></a>
## What MSI's Windows drivers would add (checked 2026-12-22)

| MSI download | On CachyOS |
|---|---|
| Realtek audio 6.0.8858.1 | nothing to add: it has no tuning of its own for this board (`1462:12BE`) |
| Nahimic 3 | the speaker correction, see above |
| Serial IO (touchpad bus) 30.100.1915.1 | kernel driver `intel-lpss`, same four I2C controllers |
| Intel Wi-Fi and Bluetooth 21.60 (AX201) | kernel drivers `iwlwifi` and `btusb` |
| Realtek LAN 10.36 | kernel driver `r8169` |
| Intel ME 1944.14 | kernel driver `mei_me` |
| Intel RST 17.8 | not needed: `ahci` and `nvme` run the drives |
| Intel chipset 10.1.18263 | only device names for Windows, no driver |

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

- `wpa_supplicant ... multicast RX registrations are not supported`: Wi-Fi Direct isn't supported by the
  Wi-Fi driver. Normal Wi-Fi isn't affected.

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

<!-- checkup:found:start -->
## Also set up on this laptop (found by Computer Manager)

Computer Manager found these on the laptop and added them to its profile, so **My setup** redoes them after a reinstall. Remove anything you don't want with **Found on this computer** on the My setup page.

**Groups** (log out and back in afterwards)
```bash
sudo usermod -aG nopasswdlogin <your-username>
```
<!-- checkup:found:end -->

---

## Fix log

Entries below are added automatically by Computer Manager when a problem it found has been fixed.

<!-- checkup:fix-log -->

### 2026-12-26 · MSI GF75 Thin · MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire)
- **Problem:** Missing: msi-speaker-tuning.service
- **Fix:** MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire)
- **More:** [MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Waywallen live wallpapers
- **Problem:** Waywallen's Plasma wallpaper plugin isn't installed
- **Fix:** Waywallen live wallpapers
- **More:** [Waywallen live wallpapers](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Microsoft fonts for Office documents
- **Problem:** Ttf-ms-win11-auto isn't installed
- **Fix:** Microsoft fonts for Office documents
- **More:** [Microsoft fonts for Office documents](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Webcam Switch: turn the camera on and off from the panel (stays off after a reboot)
- **Problem:** Missing: webcam
- **Fix:** Webcam Switch: turn the camera on and off from the panel (stays off after a reboot)
- **More:** [Webcam Switch: turn the camera on and off from the panel (stays off after a reboot)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Hibernation (16 GiB swapfile, resume from it)
- **Problem:** There's no swapfile, so the laptop can't hibernate
- **Fix:** Hibernation (16 GiB swapfile, resume from it)
- **More:** [Hibernation (16 GiB swapfile, resume from it)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Apps and settings found on this laptop
- **Problem:** Removed apps are back: gcc-libs, libobjc.
- **Fix:** Restored apps and settings found on this laptop
- **More:** [Apps and settings found on this laptop](#also-set-up-on-this-laptop-found-by-computer-manager)

### 2026-12-26 · MSI GF75 Thin · Control this laptop from another computer over SSH
- **Problem:** Not switched on: sshd
- **Fix:** Control this laptop from another computer over SSH
- **More:** [Control this laptop from another computer over SSH](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-26 · MSI GF75 Thin · USB drives auto-mount
- **Problem:** KDE isn't set to auto-mount USB drives.
- **Fix:** Turned on KDE's USB drive auto-mounting
- **More:** [USB drives auto-mount](#usb-automount)

### 2026-12-26 · MSI GF75 Thin · Built-in mic: fan noise removed
- **Problem:** Missing packages: noise-suppression-for-voice
- **Fix:** Built-in mic: fan noise removed
- **More:** [Built-in mic: fan noise removed](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Bluetooth calls without static (mSBC off)
- **Problem:** Missing: 51-no-msbc.conf
- **Fix:** Bluetooth calls without static (mSBC off)
- **More:** [Bluetooth calls without static (mSBC off)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Bigger audio buffer for every app (no hiccups in games)
- **Problem:** Missing: 60-min-buffer.conf
- **Fix:** Bigger audio buffer for every app (no hiccups in games)
- **More:** [Bigger audio buffer for every app (no hiccups in games)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · NTFS flash drives: repair tools and fallback driver
- **Problem:** Missing packages: ntfs-3g ntfsprogs
- **Fix:** NTFS flash drives: repair tools and fallback driver
- **More:** [NTFS flash drives: repair tools and fallback driver](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · MSI fan, power and battery driver (full msi-ec, built for this laptop)
- **Problem:** Missing packages: dkms
- **Fix:** MSI fan, power and battery driver (full msi-ec, built for this laptop)
- **More:** [MSI fan, power and battery driver (full msi-ec, built for this laptop)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton
- **Problem:** Missing packages: cachyos-gaming-meta cachyos-gaming-applications umu-launcher
- **Fix:** Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton
- **More:** [Gaming stack: Steam, Heroic, Lutris, MangoHud, proton-cachyos, GE-Proton](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Bigger NVIDIA shader cache
- **Problem:** NVIDIA's shader cache is at its small default
- **Fix:** Bigger NVIDIA shader cache
- **More:** [Bigger NVIDIA shader cache](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Game GPU switcher (Meta+Alt+G: auto, Intel, NVIDIA)
- **Problem:** Missing: intel-run gpu-run steam-gpu steam-restart gpu-mode-cycle gpu-mode
- **Fix:** Game GPU switcher (Meta+Alt+G: auto, Intel, NVIDIA)
- **More:** [Game GPU switcher (Meta+Alt+G: auto, Intel, NVIDIA)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Game GPU widget for the panel
- **Problem:** The Game GPU widget isn't installed
- **Fix:** Game GPU widget for the panel
- **More:** [Game GPU widget for the panel](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · msi-session: headset switching, call mode, weekly update reminder
- **Problem:** Missing packages: noise-suppression-for-voice
- **Fix:** msi-session: headset switching, call mode, weekly update reminder
- **More:** [msi-session: headset switching, call mode, weekly update reminder](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Keyboard filter: no more double letters from worn switches, on any keyboard you connect
- **Problem:** Missing: key-debounce
- **Fix:** Keyboard filter: no more double letters from worn switches, on any keyboard you connect
- **More:** [Keyboard filter: no more double letters from worn switches, on any keyboard you connect](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Kup backups
- **Problem:** Missing packages: kup bup
- **Fix:** Kup backups
- **More:** [Kup backups](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Printing and scanning
- **Problem:** Missing packages: cups-browsed print-manager sane-airscan skanpage
- **Fix:** Printing and scanning
- **More:** [Printing and scanning](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-26 · MSI GF75 Thin · Everyday apps: LibreOffice, Discord, Spotify
- **Problem:** Missing packages: libreoffice-fresh discord spotify-launcher
- **Fix:** Everyday apps: LibreOffice, Discord, Spotify
- **More:** [Everyday apps: LibreOffice, Discord, Spotify](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-26 · MSI GF75 Thin · Google Chrome
- **Problem:** Google-chrome isn't installed
- **Fix:** Google Chrome
- **More:** [Google Chrome](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-26 · MSI GF75 Thin · fastfetch greeting in fish
- **Problem:** Fastfetch isn't set to run when a terminal opens.
- **Fix:** Repaired the fastfetch greeting in fish
- **More:** [fastfetch greeting in fish](#fastfetch)


