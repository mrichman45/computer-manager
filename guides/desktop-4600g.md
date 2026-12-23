# Custom desktop (Ryzen 5 4600G): Linux guide

| | |
|---|---|
| **Hardware** | Custom mini-ITX desktop: Gigabyte A520I AC, AMD Ryzen 5 4600G (6 cores, 12 threads) with Radeon (Vega 7) graphics and no separate graphics card, 16 GB DDR4-3200 (2 × 8 GB), 1 TB Samsung 990 PRO NVMe, Realtek gigabit Ethernet, Realtek RTL8821CE Wi-Fi and Bluetooth |
| **System** | CachyOS, Cinnamon desktop |
| **Computer Manager profile** | `desktop-4600g` in [`machines.json`](../machines.json) |

This computer uses the **fish** shell (the CachyOS default).

The **Computer Manager** app in this repo checks that every fix below is still in place and still works.
**My setup** applies all of them in one go (after a reinstall, for example). When a problem
Computer Manager found gets fixed, it adds an entry to the [Fix log](#fix-log) at the bottom.

> **Placeholders.** Personal details are replaced so this repo can be public:
> `<your-username>` your login name · `<hostname>` the computer's network name ·
> `<router-or-dns-ip>` an IP address on your network. Use your own values when you copy a command.

**What to expect.** A simple everyday computer for someone who isn't technical: Firefox, LibreOffice,
USB sticks, and updates from an icon near the clock. It runs **Cinnamon**, not KDE: it looks and
behaves like Windows, with fewer settings to get lost in. Everything in it is AMD or Realtek and works on Linux without
drivers. There's no NVIDIA card, so none of the laptops' GPU switching applies. It is
set up to be dull and reliable: the LTS kernel, official packages only, and a restore point before
every update. [For the person using this computer](#for-the-person-using-this-computer) is the page
written for him.

---
## Reinstalling this computer

### 1. Before installing

- **Back up** anything you want to keep: the installer erases the whole drive.
- In the BIOS (**Del** at power-on; **F2** switches Easy and Advanced Mode): on the **Boot** page,
  **CSM Support: Disabled** (so it starts the UEFI way) and **Secure Boot: Disabled** for the install.
  The [Secure Boot section](#secure-boot-do-this-last) turns it back on at the end, with your own keys.
  Save with **F10**.
- Make a CachyOS USB stick (Rufus in **DD Image mode** on Windows) and boot it with **F12** (boot menu)
  at power-on: pick the stick's **UEFI:** entry.

### 2. Install CachyOS

1. Choose **Cinnamon** as the desktop, and the **Limine** boot loader (the default).
2. Partitioning: **Erase disk** on the 931.5 GB `nvme0n1` (not the USB stick), file system **Btrfs**
   (the default): it gives automatic restore points before every update.
3. Swap: **no swap partition**. CachyOS uses compressed memory (zram) instead.
4. User: a lowercase username, and tick **Use the same password for the administrator account**: it's
   the password updates ask for.

### 3. First boot and checks

Install Computer Manager:
```bash
sudo pacman -S --needed git base-devel
git clone https://github.com/mrichman45/computer-manager ~/.local/src/computer-manager
cd ~/.local/src/computer-manager && makepkg -si
```
Open **Computer Manager** from the app menu, go to **My setup**, and press **Check this computer**, then **Apply … fixes**. It
recognises the computer by its processor, asks for your password once, applies every step below, then
lists anything that has to be done by hand (the computer's name, LibreOffice's save format, rebooting).
Computer Manager is a Qt app and runs fine on Cinnamon.

<a id="kernel"></a>
#### The LTS kernel

Then switch to the LTS kernel, like the laptops: Computer Manager's *Kernel* check installs
`linux-cachyos-lts` and, once you have rebooted into it, removes the other kernel. LTS changes less
often, which is what a computer like this needs.

**Keep it stable:** install only from the official repositories (`pacman` or Cachy-Update), no AUR, no
`[cachyos-testing]`, nothing ending in `-git`, and leave `scx_loader` off.

---
<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this computer: the guide's steps

Every setup section of this guide is a step in `steps/desktop-4600g/`: a test that says whether it's
done, and the commands that do it. **My setup** runs every step that isn't done, with one
password prompt; steps already done are skipped. Optional steps start unticked;
`computerctl apply --optional` includes them.

| Step | Guide section | How |
|---|---|---|
| NTFS tools and update snapshots | 3. First boot and checks | automatic |
| First-boot checks: firewall, snapshots, fish | 3. First boot and checks | automatic |
| The computer has its own name | 3. First boot and checks | you do it; Computer Manager checks |
| Drive health tools, monthly scrub, and trim done once | 3. First boot and checks | automatic |
| Hardware video on the Radeon graphics (check tool) | 4. Graphics and video | automatic |
| Firefox and LibreOffice, with English spell check | 5. Firefox and LibreOffice | automatic |
| LibreOffice saves in Word and Excel format | 5. Firefox and LibreOffice | you do it; Computer Manager checks — once LibreOffice has been opened |
| NTFS USB drives open even after Windows (in-use mark cleared automatically) | USB drives that won't open after Windows | automatic |
| USB drives open by themselves (Cinnamon) | Auto-mount USB drives | automatic — only on Cinnamon |
| Wi-Fi stays connected (RTL8821CE power saving off) | Wi-Fi drops or freezes the computer | optional (unticked) — only on this Wi-Fi card |
| Backups app (Deja Dup) | Backups of your files | automatic |
| Limine re-signs itself after every snapshot (Secure Boot) | Secure Boot (do this last) | automatic — only when pacman -Q sbctl |
| Secure Boot is on | Secure Boot (do this last) | you do it; Computer Manager checks |
| Update notifier near the clock (Cachy-Update) | Updates with Cachy-Update | automatic |
| Update Computer icon on the desktop | Updates with Cachy-Update | automatic — once Cachy-Update is installed |
| Keyboard filter: no more double letters from worn switches, on any keyboard you connect | Keyboards that type letters twice | automatic |

Computer Manager also checks, outside the steps, that name lookups are quick ([Network](#network)).

---
## 4. Graphics and video

The Radeon graphics use the standard `amdgpu` driver, and Mesa's VA-API driver (part of `mesa`)
decodes H.264, HEVC and VP9 video in hardware. `vainfo` should name the **Mesa Gallium driver** for
**radeonsi** and list `VAProfileH264…`, `VAProfileHEVC…` and `VAProfileVP9…` entries. Firefox uses it
by default on AMD: **about:support → Media** shows hardware decoding as available.

Sound: the back panel's jacks, or a monitor's speakers over HDMI/DisplayPort. If sound comes out of the
wrong one, pick the output from the speaker icon near the clock; it's remembered.

---
## 5. Firefox and LibreOffice

`libreoffice-still` is the conservative edition (`libreoffice-fresh` is also accepted). `hunspell-en_us`
gives it American English spell check.

- **Default browser:** System Settings → **Preferred Applications** → Web: **Firefox**.
- **Pin to the panel:** right-click **Firefox**, **LibreOffice Writer** and **LibreOffice Calc** in the
  menu → **Add to panel**. **Add to desktop** puts an icon on the desktop too, which suits someone
  coming from Windows.
- **Save in Word and Excel format**, so files open for people on Windows and no format question pops
  up: in Writer, **Tools → Options → Load/Save → General**, **Always save as** **Word 2007-365** for
  Text document, then **Excel 2007-365** for Spreadsheet, and untick **Warn when not saving in ODF or
  default format**. Computer Manager checks this once LibreOffice has been opened.
- **Bigger text** if wanted: System Settings → **Fonts** → **Text scaling factor** (1.2 is a good start).

---
## Updates and packages

<a id="reading-an-update-list"></a>
### Reading an update list

- **Kernel** (`linux-cachyos-*`) packages in the list mean **reboot afterwards**.
- Always update with `sudo pacman -Syu` (or Cachy-Update). Never `pacman -Sy <package>` on its own: that's a
  partial upgrade and can break programs.
- Use `sudo <command>` rather than `sudo su`.

<a id="install-404"></a>
### "404" errors when installing a package

**Symptom:** `failed retrieving file ... The requested URL returned error: 404`
**Cause:** the package list is out of date, or one mirror hasn't caught up yet.
**Fix:**
```bash
sudo pacman -Syu <package>
# still 404? refresh everything and re-rank mirrors
sudo pacman -Syyu
sudo cachyos-rate-mirrors
```

<a id="discover"></a>
<a id="cachy-update"></a>
### Updates with Cachy-Update

Discover and its weekly bell are KDE's, so on Cinnamon updates come from **Cachy-Update**, CachyOS's own
update notifier (a fork of Arch-Update). Its icon sits near the clock and changes when updates are
waiting; clicking it opens a terminal that lists them, asks for the password and runs `pacman -Syu`,
so `snap-pac` still takes a restore point before and after. Computer Manager's step installs it and turns the
icon on at login (`cachy-update --tray --enable`; CachyOS Hello → Apps/Tweaks → **Cachy Update
enabled** does the same). If the icon doesn't appear after logging in, a known Cinnamon quirk:
```bash
systemctl --user enable --now arch-update-tray.service
```
**Update Computer icon.** Computer Manager's step also puts an **Update Computer** icon on the desktop that
runs `cachy-update` in a terminal, the same update as the clock icon:
```bash
set d (xdg-user-dir DESKTOP)
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Update Computer' 'Comment=Install updates (a restore point is saved first)' 'Exec=cachy-update' 'Icon=system-software-update' 'Terminal=true' 'Categories=System;' > $d/update-computer.desktop
chmod +x $d/update-computer.desktop
gio set $d/update-computer.desktop metadata::trusted true
```
If Cinnamon says **Untrusted application launcher** the first time, click **Trust and Launch**.

`pacman -Qm` should print nothing (everything comes from the official repositories). Don't run
Cachy-Update and `sudo pacman -Syu` at the same time.

<a id="snapshot-restore"></a>
### Making a restore point permanent

After starting from a snapshot in the boot menu, the system runs from it until the next restart. To
make it the real system, while started into the snapshot: `sudo limine-snapper-restore`, pick it,
restart. Find out which update broke things before updating again (`sudo snapper list`).

---
## Wi-Fi

<a id="wifi-rtw88"></a>
### Wi-Fi drops or freezes the computer

The Realtek RTL8821CE uses the kernel's `rtw88` driver. Its deep power-saving state, together with
PCIe power saving, makes this card drop the connection, and on some machines freezes the whole system
(reported on linux-wireless in March 2026). Skip this on a network cable. On Wi-Fi, turn both off
(Computer Manager's optional step *Wi-Fi stays connected* does this):
```bash
printf 'options rtw88_pci disable_aspm=1\noptions rtw88_core disable_lps_deep=1\n' | sudo tee /etc/modprobe.d/rtw88.conf
```
Then switch the computer fully off and on again. On a desktop the extra power is negligible. Check:
`cat /sys/module/rtw88_core/parameters/disable_lps_deep /sys/module/rtw88_pci/parameters/disable_aspm`
prints `Y` twice. To undo it, delete `/etc/modprobe.d/rtw88.conf` and reboot.

---

## Drives

<a id="usb-automount"></a>
### Auto-mount USB drives

Cinnamon's file manager (Nemo) mounts USB drives when they're plugged in. Computer Manager's step makes sure
both settings are on (mount, and open a window):
```bash
gsettings set org.cinnamon.desktop.media-handling automount true
gsettings set org.cinnamon.desktop.media-handling automount-open true
```
Always eject before unplugging (the eject arrow beside the drive in Nemo's sidebar).

<a id="ntfs"></a>
### USB drives that won't open after Windows

**Symptom:** *wrong fs type, bad option, bad superblock on /dev/sdX1* when opening an NTFS stick or
drive, and `sudo dmesg | tail` says `volume is dirty and "force" flag is not set`.
**Cause:** Windows left its "in use" mark on the drive, because it was pulled out without ejecting (or
the Windows PC shut down with Fast Startup on). Linux won't open a drive with that mark.
**Fix:** automatic. Computer Manager's step *NTFS USB drives open even after Windows* installs a udev rule that
runs `ntfsfix -d` on an NTFS **USB** drive the moment it is plugged in, only if the mark is set.
Internal drives are never touched. By hand: `sudo ntfsfix -d /dev/sdX1` (with the `-d`; without it,
ntfsfix *sets* the mark instead). `ntfsfix` comes from `ntfsprogs`; don't install `ntfs-3g` instead,
which can take over from the kernel's faster `ntfs3` driver.
If Nemo tries to open the drive at the same moment the fix runs and the first try fails, click it in
Nemo again a second later.

`journalctl -u 'ntfs-usb-autofix@*' -n 20` shows what it did. It clears the mark and fixes simple
problems only: a drive pulled out in the middle of a copy can still have a damaged file, which needs
`chkdsk /f` on a Windows PC.

<a id="backups"></a>
### Backups of your files

Restore points undo a bad update but don't protect documents and photos. **Backups** (Deja Dup, in
the menu) backs them up to an external drive on a schedule and keeps older copies of each file.
Point it at the external drive and turn on **Back up automatically**. Drive health: the **Disks** app
(`gnome-disk-utility`) shows each drive's SMART status.

---

## Network

<a id="dns"></a>
### "Resolving timed out" and very slow downloads

Check how long a lookup takes: `time getent hosts wikipedia.org` should be well under 100 ms.
`resolvectl status | grep 'DNS Server'` shows which DNS server is in use (e.g. `<router-or-dns-ip>`).
Restart the router, or set DNS to `1.1.1.1, 9.9.9.9` in the connection's IPv4 settings.

---

<a id="secure-boot"></a>
## Secure Boot (do this last)

Secure Boot makes the computer check, before it starts anything, that it was signed by someone it
trusts. It is off for the install because the board only trusts Microsoft. This section adds your own
key alongside Microsoft's, the same way as on the laptops. **Do it last**, once everything else works:
if something goes wrong, turning Secure Boot off in the BIOS gets it starting again.

1. **Setup Mode.** Reboot into the BIOS (`systemctl reboot --firmware-setup`, or **Del** at power-on).
   Under **Boot → Secure Boot**, set **Secure Boot Mode** to **Custom**, then **Reset To Setup Mode**
   (under **Key Management** on some BIOS versions, or worded as deleting all Secure Boot variables).
   Leave Secure Boot itself off, save with **F10**, and boot back into CachyOS.
2. **Your keys:**
   ```bash
   sudo pacman -S sbctl
   sudo sbctl status                    # Setup Mode: Enabled
   sudo sbctl create-keys
   sudo sbctl enroll-keys --microsoft --firmware-builtin
   sudo sbctl status                    # Setup Mode: Disabled; Vendor Keys: microsoft
   ```
   If `enroll-keys` says the firmware isn't in Setup Mode, step 1 didn't take: do it again.
3. **Run Computer Manager.** Its step *Limine re-signs itself after every snapshot* turns on
   `ENABLE_ENROLL_LIMINE_CONFIG=yes` in `/etc/default/limine`, adds a checksum to the boot splash if
   there is one, and signs Limine.
4. **Do not sign anything else under `/boot` by hand**, and never run `sbctl-batch-sign`. Signing those
   files changes them, so their fingerprints no longer match and Limine stops with a checksum error.
5. **Turn Secure Boot on** in the BIOS (Boot → Secure Boot: **Enabled**), save, and start up.
   `sudo sbctl status` shows **Secure Boot: Enabled**.

**If it won't start** after turning Secure Boot on: turn it off in the BIOS again, boot, and run
`sudo sbctl verify` and Computer Manager.

---

## Firmware

<a id="firmware"></a>
### BIOS updates

Gigabyte doesn't publish this board's BIOS through Linux's firmware service (`fwupd`), so BIOS updates
are by hand and rarely needed. Download the BIOS for the **A520I AC** from Gigabyte's support page,
put it on a FAT32 USB stick, press **End** at power-on to open **Q-Flash**, and pick the file. Never
switch the computer off during it. A BIOS update resets the settings: set **CSM Support: Disabled**
again, and Secure Boot may need the [Secure Boot section](#secure-boot-do-this-last) redone.

---

<a id="for-the-person-using-this-computer"></a>
## For the person using this computer

**Updating (about once a week).** When the CachyOS update icon near the clock shows updates
waiting, or once a week anyway:

1. Click the update icon near the clock, or double-click **Update Computer** on the desktop. A window
   opens with a list of updates.
2. When it asks, press **Enter** to go ahead, then type your password (nothing shows while you type;
   that's normal) and press **Enter**.
3. Wait until it says it's done, then press **Enter** to close the window. If it says to restart,
   restart. Don't switch the computer off while it's updating.

The computer saves a restore point before every update by itself, so an update can always be undone.

**Sending a document to someone.** LibreOffice saves in the same format as Word, so people on Windows
can open what you send.

**USB sticks.** Plug it in and a window with its files opens by itself. Before pulling it out, click
the eject arrow next to it in the file manager's sidebar.

**An app stops responding.** Wait a minute. If it's still stuck, click the **X** in its corner and
choose **Force Quit** when asked, or right-click its button on the panel and choose **Close**.

**The whole computer freezes.** Hold the power button for 10 seconds until it switches off, wait a few
seconds, then press it again. Anything you hadn't saved is lost, but your files are fine.

**The internet or sound stops working.** Restart the computer first (menu → the power button →
**Restart**). That fixes most things.

**The computer doesn't start properly after an update.** Go back to how it was before:

1. Switch the computer on. A dark menu with a list appears for a few seconds; press the **down arrow**
   once to stop it from continuing by itself.
2. Choose **Snapshots** with the arrow keys and press **Enter**.
3. Choose the newest entry from before the update (listed with dates, newest first), press **Enter**,
   then choose the first item in the next list.
4. The computer starts as it was before the update. Your documents and photos are never affected.
5. Call for help so it can be made permanent ([Making a restore point permanent](#snapshot-restore)).
   Until then, choose the snapshot again each time you switch the computer on.

**Never** type commands that a website, pop-up, email or caller tells you to, and never let anyone
"connect to your computer to fix it". Don't install apps from websites. When in doubt, ask.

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
