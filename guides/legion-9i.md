# Lenovo Legion 9i Gen 10: Linux guide

| | |
|---|---|
| **Hardware** | Legion 9i 18IAX10 (83EY): Core Ultra 9 275HX, RTX 5090 Laptop, 64 GB, 18" 3840×2400 240 Hz, Wi-Fi 7 (Killer BE1750x) |
| **System** | CachyOS, KDE Plasma 6 on Wayland, fish |
| **Computer Manager profile** | `legion-9i` in [`machines.json`](../machines.json) |

**Written before the laptop arrived (2026-12-30).** Nothing here has run on it yet. The software parts work on the Legion Pro 7 16IRX8H.
The hardware parts come from Lenovo's specification and from people running Linux on this model or on the Legion Pro 7 Gen 10.

> **Placeholders.** `<your-username>` your login name · `<card>` the RTX's address, see [Graphics](#graphics-which-gpu-runs-what)

---
## Reinstalling this laptop

1. Leave Windows on its own SSD and put CachyOS on the other one, with **KDE Plasma** and **Limine**. Both SSDs are 2 TB: go by the
   model name, not the size, and turn off Windows' Device encryption first.
2. Install Computer Manager:
   ```bash
   sudo pacman -S --needed git base-devel
   git clone https://github.com/mrichman45/computer-manager ~/.local/src/computer-manager
   cd ~/.local/src/computer-manager; and makepkg -si
   sudo systemctl enable --now computer-manager.service
   ```
3. Open **Computer Manager** → **My setup** → **Check this computer** → **Apply … fixes**, then restart.

Don't bring these over from another laptop: `~/.config/computer-manager`, `~/.config/pipewire`, `~/.config/wireplumber`,
`~/.local/state/wireplumber`, `/etc/modprobe.d`. They have the other laptop's devices in them.

---
## Hardware notes

| Part | Linux |
|---|---|
| Power modes, four fan speeds, temperatures | LenovoLegionLinux has known this model since August 2026 (tested by its author on BIOS RZCN32WW) |
| Fan curves, full-speed fans, power limits, overclocking | Not in the driver for this model |
| Charge limit, rapid charging, Fn lock | Unknown. Computer Manager shows what the drivers offer |
| Graphics mode | Change it in the BIOS (F2). The driver's switch hasn't been tried here |
| Speakers | Unknown amplifier, see [Sound](#sound) |
| Keyboard lights, macro keys | Not supported by Computer Manager yet: it only knows the 16IRX8H's keyboard (`048d:c988`) |

---
<a id="set-up-this-laptop-the-guide-s-steps"></a>
## Set up this laptop: the guide's steps

Every setup part is a step in `steps/legion-9i/`: a test that says whether it's done, and the commands that do it. **My setup** runs
the ones that aren't done. A file changed on this laptop is never overwritten.

Not a step, on purpose: mounting NTFS drives. With Windows on a second SSD, the app could take that for the games drive.

---
## First boot

Step **First-boot checks** turns on multilib, the firewall, snapshots in the boot menu and fish.

## Which kernel

The newest kernel (`linux-cachyos`) is the main one here and LTS the spare. The speaker driver that similar 2025 Legions need first came
with 7.3. Each kernel needs its own NVIDIA package, or it starts to a black screen; the step **Base packages** installs both sets.

LTS alone is fine once CachyOS's LTS is 7.3 or newer, or if speakers, Wi-Fi, Fn+Q and sleep all work with it.

## Power modes and the Legion driver

```bash
cat /sys/firmware/acpi/platform_profile_choices     # before and after installing the driver: still the same modes?
sensors                                             # four fans; 3 and 4 only turn above about 77 °C
```

If the modes are gone after installing the driver, two drivers want the same firmware interface (it happened on related models). Remove it:
`sudo pacman -Rns lenovolegionlinux-dkms-git`, then restart. Don't install `legiond`, and don't load the module with `force=1`.

Performance needs the charger, as in Windows.

---
<a id="computer-manager"></a>
## Computer Manager on this laptop

It recognizes this model since 1.2.13. The parts made for the 16IRX8H stay off by themselves: power automation, Tuning, fans at full speed,
the graphics switch, Lighting, Macro keys and Custom mode. The rest works by what the drivers offer.

**Session automation** looks up the names of this laptop's speakers, microphone and HDMI sound at every login and keeps them in
`~/.local/state/legion-session/devices`. If it picked the wrong ones, set them yourself in `~/.config/computer-manager/legion-session.conf`:

```bash
SPEAKERS="alsa_output.…"       # pactl list short sinks
BUILTIN_MIC="alsa_input.…"     # pactl list short sources
```

## Graphics: which GPU runs what

App windows run on Intel. Games run on the RTX on the charger and on Intel on battery. After applying the steps, restart, then:

```bash
gpu-run --which                                                    # nvidia on the charger, intel on battery
grep -l 0x10de /sys/bus/pci/devices/*/vendor                       # the RTX's address; the .1 is its HDMI sound
cat /sys/bus/pci/devices/<card>/power/runtime_status               # suspended with no game open (nvidia-smi would wake it)
```

- **The RTX never sleeps:** Discord's **H.264 Hardware Acceleration**, programs that run `nvidia-smi`, and the RTX's HDMI sound
  (`computerctl set rtx_audio off`) are the usual reasons.
- **Keep the Intel graphics on `i915`.** Owners of the Legion Pro 7 Gen 10 advise against `xe`.

## Sound

```bash
ls /sys/bus/acpi/devices | grep -iE 'AWDZ|TIAS|TXNW|CSC'
```

| It shows | Amplifier | What to do |
|---|---|---|
| `AWDZ8399` | Awinic AW88399 | Kernel 7.3 or newer and a tuning file for this exact model: see [the project behind the driver](https://github.com/nadimkobeissi/16iax10h-linux-sound-saga). Never load another model's file, because it holds the limits that protect the speakers |
| `TIAS2781`, `TXNW2781` | Texas Instruments | The kernel does it |
| `CSC…` | Cirrus Logic | The kernel does it, with `linux-firmware` |
| nothing | | Fine if it sounds as full as in Windows |

The noise filter for the mic is optional: listen to the plain mic first.

## Hibernation

A 64 GB swapfile, because of the 64 GB of memory. Keep another 24 GB free for the RTX's memory. Get normal sleep working first.

## Waywallen

It has to run on the Intel GPU, or it keeps the RTX awake. The step sets that.

## Gaming

3840×2400 is 2.25 times the pixels of the 16IRX8H. Use DLSS, or 1920×1200, which is exactly a quarter.

<a id="elden-ring"></a>
### Elden Ring: Save Manager that updates itself

Clicking its icon looks for an update first. `er-save-manager-update` in a terminal does the same.

---
<a id="reading-an-update-list"></a>
## Updates

Restart after a kernel update. If the newest kernel breaks something, start LTS or a snapshot from the Limine menu.

<a id="nvidia-mismatch"></a>
### NVIDIA: version mismatch

`nvidia-utils`, `lib32-nvidia-utils` and both kernels' `nvidia-open` packages belong together. Update everything with `paru -Syu`, never one
package alone, then restart.

<a id="secure-boot"></a>
## Secure Boot

Last, after everything else works. Keep Microsoft's keys (`--microsoft`), because Windows is on this laptop too. Start Windows from F12.

---
<a id="webcam"></a>
## Camera

A normal and an infrared camera, so apps may list two. The shutter key switches it off in the laptop; Computer Manager's **Camera** switch is
a second one in software.

<a id="usb-automount"></a>
## Auto-mount USB drives

System Settings → Disks & Cameras → Device Auto-Mount.

## USB drives that won't open after Windows

The step clears Windows' "in use" mark when you plug the drive in.

---
<a id="dns"></a>
## Network

**No Wi-Fi after sleep** is reported for this card in the Legion Pro 7 Gen 10: `sudo systemctl restart NetworkManager`.

---
<a id="also-set-up-on-this-laptop-found-by-computer-manager"></a>
## Also set up on this laptop (found by Computer Manager)

<!-- checkup:found:start -->
<!-- checkup:found:end -->

---
## Fix log

Computer Manager adds an entry here when a problem it found gets fixed.

<!-- checkup:fix-log -->
