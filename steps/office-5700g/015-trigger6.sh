# title: Monitor on the Trigger 6 USB display adapter (open-source mct_t6 driver)
# section: Trigger 6 USB display adapter
# default: off
# when: for d in /sys/bus/usb/devices/*/; do [ "$(cat "$d/idVendor" 2>/dev/null)" = 0711 ] && grep -qE '^56([01]|5)[0-9a-f]$' "$d/idProduct" && exit 0; done; exit 1
# manual: This driver is early software and hasn't been tested on this adapter. Use it for a week before relying on it for a hearing.
# after: The monitor shows up in System Settings, Display Configuration. If it stays black: dkms status, then sudo dmesg | grep mct_t6. To go back: unplug the adapter, sudo pacman -Rns mct-t6-dkms, restart.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# github.com/projector22/Linux-driver-for-MCT-Trigger-6-USB-displays, release v0.2.2, pinned to its exact
# commit because it runs inside the kernel. To update: read the changes, then change the version and commit here.
check() {
  local v=0.2.2
  need_pkgs dkms linux-cachyos-lts-headers mct-t6-dkms || return 1
  [ "$(pacman -Q mct-t6-dkms | cut -d' ' -f2)" = "$v-1" ] || { echo "installed $(pacman -Q mct-t6-dkms | cut -d' ' -f2), this step has $v-1"; return 1; }
  modinfo mct_t6 >/dev/null 2>&1 || { echo "the driver isn't built for the running kernel ($(uname -r)): restart into linux-cachyos-lts"; return 1; }
  [ -d /sys/module/mct_t6 ] || { echo "the driver is installed but not running: sudo modprobe mct_t6"; return 1; }
}

apply() {
sudo pacman -S --needed base-devel git dkms linux-cachyos-lts-headers
if [ -d ~/.local/src/mct-t6/.git ]; then git -C ~/.local/src/mct-t6 fetch --tags origin; else git clone https://github.com/projector22/Linux-driver-for-MCT-Trigger-6-USB-displays ~/.local/src/mct-t6; fi
git -C ~/.local/src/mct-t6 checkout --detach a99ac45ce2fa7b43687e35c14b81af6956106964
cd ~/.local/src/mct-t6/packaging/arch && makepkg -f --noconfirm
sudo pacman -U --noconfirm $HOME/.local/src/mct-t6/packaging/arch/mct-t6-dkms-0.2.2-1-any.pkg.tar.zst
sudo modprobe mct_t6
}
