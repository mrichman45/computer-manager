# title: Backups app (Deja Dup)
# section: Backups of your files
# default: on
# manual: Open Backups from the menu and point it at an external drive, with automatic backups on.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs deja-dup || return 1
  return 0
}

apply() {
sudo pacman -S --needed deja-dup
}
