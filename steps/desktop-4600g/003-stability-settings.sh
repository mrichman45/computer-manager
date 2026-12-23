# title: Drive health tools, monthly scrub, and trim done once
# section: 3. First boot and checks
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs smartmontools gnome-disk-utility || return 1
  need_on btrfs-scrub@-.timer || return 1
  if findmnt -no OPTIONS / | grep -q discard=async; then need_off fstrim.timer || return 1; fi
  return 0
}

apply() {
sudo pacman -S --needed smartmontools gnome-disk-utility
sudo systemctl enable --now btrfs-scrub@-.timer
sudo findmnt -no OPTIONS / | grep -q discard=async && { systemctl disable --now fstrim.timer; systemctl reset-failed fstrim.service; }; true
}
