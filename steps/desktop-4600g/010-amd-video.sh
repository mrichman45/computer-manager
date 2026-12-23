# title: Hardware video on the Radeon graphics (check tool)
# section: 4. Graphics and video
# default: on
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs libva-utils || return 1
  return 0
}

apply() {
sudo pacman -S --needed libva-utils
}
