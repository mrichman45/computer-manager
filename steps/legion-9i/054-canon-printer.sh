# title: Canon UFR II printer driver
# section: Set up this laptop: the guide's steps
# default: on
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs libxml2-legacy || return 1
  pacman -Q lib32-libxml2-legacy >/dev/null 2>&1 || { echo "lib32-libxml2-legacy (AUR) is missing: the driver's 32-bit parts can't find libxml2.so.2"; return 1; }
  pacman -Q cndrvcups-lb-bin >/dev/null 2>&1 || { echo "cndrvcups-lb-bin isn't installed"; return 1; }
  return 0
}

apply() {
sudo pacman -S --needed libxml2-legacy
@aur cndrvcups-lb-bin
@aur lib32-libxml2-legacy
}
