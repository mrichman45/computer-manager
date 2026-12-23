# title: Firefox and LibreOffice, with English spell check
# section: 5. Firefox and LibreOffice
# default: on
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs firefox hunspell-en_us || return 1
  pacman -Q libreoffice-still >/dev/null 2>&1 || pacman -Q libreoffice-fresh >/dev/null 2>&1 || { echo "missing packages: libreoffice-still"; return 1; }
  return 0
}

apply() {
sudo pacman -S --needed firefox hunspell-en_us
sudo sh -c 'pacman -Q libreoffice-fresh >/dev/null 2>&1 || pacman -S --needed --noconfirm libreoffice-still'
}
