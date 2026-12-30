# title: Drive health warnings, monthly scrub, and trim done once
# section: Which kernel
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs plasma-disks smartmontools || return 1
  need_on btrfs-scrub@-.timer || return 1
  if findmnt -no OPTIONS / | grep -q discard=async; then need_off fstrim.timer || return 1; fi
}

apply() {
sudo pacman -S --needed plasma-disks smartmontools
sudo systemctl enable --now btrfs-scrub@-.timer
sudo findmnt -no OPTIONS / | grep -q discard=async && systemctl disable --now fstrim.timer; true
}
