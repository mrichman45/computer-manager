# title: Firmware updates (fwupd)
# section: Set up this laptop: the guide's steps
# manual: The BIOS (RZCN...) is updated with Lenovo's installer in Windows, on the charger.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs fwupd || return 1
}

apply() {
sudo pacman -S --needed fwupd
}
