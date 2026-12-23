# title: Compressed memory (zram) is on
# section: 4. Living with 4 GB of RAM
# default: on
# after: Reboot for zram to start.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs zram-generator || return 1
  swapon --show=NAME --noheadings 2>/dev/null | grep -q zram || { echo "no zram swap is active"; return 1; }
}

apply() {
sudo pacman -S --needed zram-generator cachyos-settings
}
