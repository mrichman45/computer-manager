# Lenovo V14 G5 IRL (i7-13620H): Linux guide

| | |
|---|---|
| **Hardware** | Lenovo V14 G5 IRL (machine type 83HD), Intel Core i7-13620H, Intel graphics only |
| **System** | CachyOS, KDE Plasma 6 |
| **Computer Manager profile** | `lenovo-i7` in [`machines.json`](../machines.json) |

This laptop uses the **fish** shell (the CachyOS default).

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
<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this laptop: the guide's steps

Every setup section of the full guide is a step in `steps/lenovo-i7/`: a test that says whether it's done,
and the commands that do it. **My setup** runs every step that isn't done, with one password
prompt; steps already done are skipped. A file changed on this laptop is never overwritten: Computer Manager
offers to save that version to the repo instead, with usernames, drive IDs and the home network
replaced by placeholders. Optional steps start unticked; `computerctl apply --optional` includes them.

Not automated, because they happen outside CachyOS or inside another app: the installer itself (install steps 1–6), the BIOS settings (VMD off, Secure Boot off), the Discover update settings, the keyboard layout switching shortcut, and Secure Boot's Setup Mode and key enrolment (section 15).
Computer Manager still tests the ones it can and says what to do.

| Step | Guide section | How |
|---|---|---|
| Sound firmware, NTFS tools and update snapshots | 7. First boot and checks | automatic |
| First-boot checks: multilib, firewall, snapshots, fish | 7. First boot and checks | automatic |
| The computer has its own name | Keeping it stable | you do it; Computer Manager checks |
| Drive health warnings, monthly scrub, and trim done once | Keeping it stable | automatic |
| CachyOS login screen and desktop theme | 8. Extra software and the CachyOS look | automatic |
| Hardware video on the Intel GPU (and Spectacle recording) | 10. Intel graphics and video | automatic |
| VLC with all plugins | VLC with all plugins | automatic |
| NTFS USB drives open even after Windows (in-use mark cleared automatically) | USB drives that won't open after Windows | automatic |
| Hibernation (16 GiB swapfile, resume from it) | 13. Hibernation | optional (unticked) |
| Battery stops charging early (lasts for years) | Stop charging at 60% | automatic — only when ls /sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode |
| Low-power settings at every start (lenovo-power) | A few power settings | automatic |
| Computer Manager: the Lenovo Vantage replacement (power modes, charge limit, USB charging, Fn lock, panel widget); removes the old Vantage if it's there | Computer Manager (the Lenovo Vantage replacement) | automatic |
| Sound follows the TV when HDMI is plugged in | If sound does not move to the TV | optional (unticked) |
| Bigger audio buffer for every app (no hiccups in games) | If the sound crackles (optional) | optional (unticked) |
| Firmware updates (fwupd) | Firmware updates | automatic |
| Kup backups | Backing up her files | automatic |
| Printing and scanning | Printers | automatic |
| Webcam Switch: turn the camera on and off from the panel (stays off after a reboot) | Webcam Switch (software camera switch) | optional (unticked) |
| Hebrew and Spanish typing and spell check | Hebrew and Spanish typing | automatic |
| Limine re-signs itself after every snapshot (Secure Boot) | 15. Secure Boot (do this last) | automatic — only when pacman -Q sbctl |
| Secure Boot is on | 15. Secure Boot (do this last) | you do it; Computer Manager checks |
| Firmware updates still work with Secure Boot | 15. Secure Boot (do this last) | automatic — only when pacman -Q sbctl && pacman -Q fwupd |
| Updates with a click in Discover | 16. Updates with Discover | automatic |
| Fingerprint reader in the power button | Lenovo's Windows drivers on Linux | automatic — only on models with a reader |
| Microphone: background noise removed (stands in for Lenovo ClearVoice) | Lenovo's Windows drivers on Linux | optional (unticked) |
| Sound, camera and Lenovo keys all have their Linux driver | Lenovo's Windows drivers on Linux | Computer Manager checks |
| Keyboard filter: no more double letters from worn switches, on any keyboard you connect | Keyboards that type letters twice | automatic |

<a id="computer-manager"></a>
## Computer Manager (the Lenovo Vantage replacement)

The app this guide belongs to (called Laptop Control until 1.0.0, when Checkup became part of it): a root service
(`computer-manager.service`), an app, a panel widget, and `computerctl` in the terminal. It shows only what this laptop's
drivers offer, such as the power mode, charge limit, USB charging and Fn lock.

My setup wants the charge limit on, so it reports it if you turn it off for a trip.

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

---

## Terminal

<a id="fastfetch"></a>
### Show fastfetch (with the CachyOS logo) in every terminal

CachyOS uses the **fish** shell. In `~/.config/fish/config.fish`:
```fish
function fish_greeting
    fastfetch --logo cachyos
end
```
The bash version (`if [ ... ]; then ... fi`) doesn't work in fish. Computer Manager's fix removes any earlier
attempts (duplicates, bash syntax, Alacritty-only versions) and keeps one correct block.

To set the logo in fastfetch's own config instead: `fastfetch --gen-config`, then in
`~/.config/fastfetch/config.jsonc` set `"logo": { "source": "cachyos" }`.

---

<a id="webcam"></a>
### Webcam not detected

1. Check the camera isn't switched off: the privacy shutter over the lens, or the camera key in the top row
   (the one with a camera icon) if this model has one.
2. `ls /dev/video*` should list `/dev/video0` (`video1` is metadata).
3. Test with `guvcview`. Only one app can use the camera at a time.

<a id="kcm-webcam"></a>
### Webcam settings page in System Settings

Installed from [kcm-webcam](https://github.com/mrichman45/kcm-webcam): **System Settings → Webcam** sets
brightness, exposure and the rest. Settings saved with **Apply** are restored at login and when the camera
is reconnected, as long as the service is enabled:
```bash
git clone https://github.com/mrichman45/kcm-webcam ~/.local/src/kcm-webcam
cd ~/.local/src/kcm-webcam && makepkg -si
systemctl --user enable --now webcam-settings.service
```
If the page disappears after a big KDE update, run `makepkg -sif` in `~/.local/src/kcm-webcam` (Computer Manager
downloads it again if it is missing).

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

## Drives

<a id="ntfs"></a>
### Windows (NTFS) drive won't mount: "wrong fs type, bad option, bad superblock"

**Symptom:** the file manager says
`Error mounting <partition> at /run/media/<your-username>/<windows-drive-uuid>: wrong fs type...`
**Cause:** Windows left the drive "dirty" (Fast Startup or filesystem errors).
`sudo dmesg | grep -i ntfs` shows `volume is dirty and "force" flag is not set`.
**Fix:**
- Best: boot Windows, run `chkdsk C: /f` as administrator, turn off Fast Startup
  (Control Panel → Power Options → "Choose what the power buttons do"), and shut down fully.
- From Linux, `ntfsfix` comes from the **ntfsprogs** package:
  ```bash
  sudo pacman -S ntfsprogs
  sudo ntfsfix -d <partition>
  ```
  This only clears the flag; it isn't a full repair.

Never use the `force` mount option.

<a id="ntfs-automount"></a>
### Auto-mount the Windows drive at boot

```bash
lsblk -f                         # find the ntfs partition's UUID
sudo mkdir -p /mnt/windows
echo 'UUID=<windows-drive-uuid>  /mnt/windows  ntfs3  defaults,uid=1000,gid=1000,umask=022,nofail,x-gvfs-show  0 0' | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo mount -a
```
`uid`/`gid` come from the `id` command (usually 1000). `nofail` lets the laptop boot even if the drive won't mount.
Computer Manager finds the Windows partition by itself, and its fix also removes duplicate or broken lines for the drive.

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
This laptop auto-mounts sticks, and KDE may try to open one at the same moment the fix runs. If the
first try still fails, click the stick in Dolphin again a second later.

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

---

<a id="secure-boot"></a>
## Secure Boot

Set up in section 15 with Computer Manager's three Secure Boot steps: your own keys enrolled **alongside**
Microsoft's, and only Limine's own program (`/boot/EFI/limine/limine_x64.efi`) signed. Limine checks every
kernel against fingerprints stored in its signed settings, so kernels never need signing. After a
kernel or Limine update nothing needs doing: sbctl re-signs Limine and `limine-update` records the new
kernel's fingerprint. `sudo sbctl verify` should show Limine as ✓ signed.

The laptop starts from `/boot/EFI/limine/limine_x64.efi` (`sudo efibootmgr`: the line matching `BootCurrent`).
`/boot/EFI/BOOT/BOOTX64.EFI` is only a backup copy, and updates don't refresh it. After a kernel or Limine
update, `sudo stat -c '%y  %n' /boot/limine.conf /boot/EFI/limine/limine_x64.efi` should show the same time for
both, or a newer one for `limine_x64.efi`. If not, run `sudo limine-enroll-config` before restarting.

`sbctl verify` also marks other files as not signed. Leave these alone (Computer Manager ignores them):
- **Kernels and snapshot kernels** under `/boot` (outside `/boot/EFI`). Signing changes the file, so its
  fingerprint no longer matches and Limine stops with a checksum error. Never run `sbctl-batch-sign`.
- **Windows' files** under `/boot/EFI/Microsoft/`. They're signed by Microsoft, which the laptop trusts.

An older version of Computer Manager signed two snapshot kernels on this laptop (Fix log, 2026-12-03). Take
them off sbctl's list so it doesn't keep re-signing them:
```bash
sudo sbctl list-files | grep limine_history                                   # see what's listed
sudo sbctl list-files | grep limine_history | xargs -r -n1 sudo sbctl remove-file
```
Starting from those two boot snapshots may now stop with a checksum error; the normal boot entry isn't
affected, and the snapshots are replaced as new ones are taken.

If it won't start after turning Secure Boot on: turn it off in the BIOS again, boot, and run
`sudo sbctl verify` and Computer Manager.

---

## Firmware

<a id="firmware-power"></a>
### Firmware update: "System power is too low"

`fwupdmgr update` refuses to write firmware (BIOS or the Secure Boot blocklist) unless the charger is
connected **and the battery is above 25%**. Plug in, let it charge past 25%, and run it again. Check with
`cat /sys/class/power_supply/BAT*/capacity` (the charge) and `cat /sys/class/power_supply/A*/online`
(`1` = charger connected). Don't use `--ignore-power` on a low battery.

Lenovo publishes this model's BIOS on LVFS, so `fwupdmgr get-updates` shows BIOS updates too.

---

<a id="windows-drivers"></a>
## Lenovo's Windows drivers on Linux

Windows drivers can't run on Linux. This is what each of Lenovo's packages for the 83HD does, and what does
the same job here (checked against the packages and BIOS PMCN49WW, December 2026).

| Lenovo package | Hardware | On Linux |
|---|---|---|
| Senary Audio 3.48.118.3014 | Senary SN6147, answers as `14f1:1f87`, subsystem `17aa:380e` | In the kernel (Conexant codec driver, listed as SN6140) |
| Lenovo ClearVoice (in the audio package) | Software only | Step `mic-noise` (optional) |
| Camera (Realtek, Sunplus, Sonix) | Standard USB webcam | In the kernel (`uvcvideo`). The package adds only effects |
| Fingerprint (FPC, Goodix, ELAN) | `10a5:d805`, `27c6:659a` or `04f3:0c8c` | Step `fingerprint` (`fprintd`). Many 83HD models have no reader |
| BIOS PMCN49WW | | `fwupdmgr get-updates`, or run Lenovo's `.exe` in Windows |
| Mother Board Self-repair Tool (84E1-84E4) | | **Don't run it.** For other models, and what it writes can't be changed again |

Your BIOS version: `cat /sys/class/dmi/id/bios_version`.

### Power modes

The power slider tells the BIOS which mode to use, but the BIOS only raises a flag. **Computer Manager**
reads the flag and sets the limits from Lenovo's own table in the BIOS, which Intel's software does on Windows.
`thermald` isn't needed, and the two shouldn't run together. For the i7:

| Mode | Long-term power | Short bursts |
|---|---|---|
| Quiet | 12-16 W | 29 W |
| Balanced | 16-18 W | 45 W |
| Performance | 20-26 W | 51 W |

`computerctl status` shows the limit in use.

---

<!-- checkup:found:start -->
## Also set up on this laptop (found by Computer Manager)

Computer Manager found these on the laptop and added them to its profile, so **My setup** redoes them after a reinstall. Remove anything you don't want with **Found on this computer** on the My setup page.

**Apps**
```bash
sudo pacman -S --needed bup cups-browsed discover github-cli kup packagekit-qt6 print-manager sddm-kcm
```

**Services**
```bash
sudo systemctl enable --now cups-browsed.service
sudo systemctl enable --now lenovo-power.service
```

**Groups** (log out and back in afterwards)
```bash
sudo usermod -aG nopasswdlogin <your-username>
```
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

### 2026-12-03 · Lenovo V14 G5 (i7-13620H) · NTFS USB drives open even after Windows (in-use mark cleared automatically)
- **Problem:** Missing: ntfs-usb-autofix@.service
- **Fix:** NTFS USB drives open even after Windows (in-use mark cleared automatically)
- **More:** [NTFS USB drives open even after Windows (in-use mark cleared automatically)](#set-up-this-laptop-the-guide-s-steps)



### 2026-12-03 · Lenovo V14 G5 (i7-13620H) · System up to date
- **Problem:** 4 updates available.
- **Fix:** Updated the system
- **More:** [System up to date](#reading-an-update-list)



### 2026-12-03 · Lenovo i7-13620H · Secure Boot files signed
- **Problem:** Not signed (the laptop won't boot them): /boot/EFI/BOOT/BOOTX64.EFI, /boot/cc8a099c2f084938bd8561bde2a6d2ca/limine_history/vmlinuz_sha256_c945f7e28e1824bf4fdefbdde244b007399969f18fb9971e3f7b2c90672b5b32, /boot/cc8a099c2f084938bd8561bde2a6d2ca/limine_history/vmlinuz_sha256_cfcf0f5b83c0300573dff9c91b2bf84750bbfa8eb61d8bda3e4fd2301aa0a446
- **Fix:** Signed the unsigned boot files with sbctl
- **More:** [Secure Boot files signed](#secure-boot)

### 2026-12-03 · Lenovo i7-13620H · fastfetch greeting in fish
- **Problem:** Fastfetch isn't set to run when a terminal opens.
- **Fix:** Repaired the fastfetch greeting in fish
- **More:** [fastfetch greeting in fish](#fastfetch)

### 2026-12-03 · Lenovo i7-13620H · Drive health warnings, monthly scrub, and trim done once
- **Problem:** Should be off: fstrim.timer
- **Fix:** Drive health warnings, monthly scrub, and trim done once
- **More:** [Drive health warnings, monthly scrub, and trim done once](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · CachyOS login screen and desktop theme
- **Problem:** Missing packages: cachyos-themes-sddm sddm-kcm
- **Fix:** CachyOS login screen and desktop theme
- **More:** [CachyOS login screen and desktop theme](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Hibernation (16 GiB swapfile, resume from it)
- **Problem:** There's no swapfile, so the laptop can't hibernate
- **Fix:** Hibernation (16 GiB swapfile, resume from it)
- **More:** [Hibernation (16 GiB swapfile, resume from it)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Battery stops charging early (lasts for years)
- **Problem:** The battery charges to 100% (conservation mode is off)
- **Fix:** Battery stops charging early (lasts for years)
- **More:** [Battery stops charging early (lasts for years)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Low-power settings at every start (lenovo-power)
- **Problem:** Missing: lenovo-power
- **Fix:** Low-power settings at every start (lenovo-power)
- **More:** [Low-power settings at every start (lenovo-power)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Sound follows the TV when HDMI is plugged in
- **Problem:** Missing: hdmi-audio-follow
- **Fix:** Sound follows the TV when HDMI is plugged in
- **More:** [Sound follows the TV when HDMI is plugged in](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Bigger audio buffer for every app (no hiccups in games)
- **Problem:** Missing: 60-min-buffer.conf
- **Fix:** Bigger audio buffer for every app (no hiccups in games)
- **More:** [Bigger audio buffer for every app (no hiccups in games)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Kup backups
- **Problem:** Missing packages: kup bup
- **Fix:** Kup backups
- **More:** [Kup backups](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Printing and scanning
- **Problem:** Missing packages: cups-browsed print-manager
- **Fix:** Printing and scanning
- **More:** [Printing and scanning](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Limine re-signs itself after every snapshot (Secure Boot)
- **Problem:** The boot splash has no checksum (Limine stops with Secure Boot on)
- **Fix:** Limine re-signs itself after every snapshot (Secure Boot)
- **More:** [Limine re-signs itself after every snapshot (Secure Boot)](#set-up-this-laptop-the-guide-s-steps)

### 2026-12-03 · Lenovo i7-13620H · Updates with a click in Discover
- **Problem:** Missing packages: discover packagekit-qt6
- **Fix:** Updates with a click in Discover
- **More:** [Updates with a click in Discover](#set-up-this-laptop-the-guide-s-steps)


