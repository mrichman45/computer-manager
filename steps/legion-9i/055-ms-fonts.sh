# title: Microsoft fonts for Office documents
# section: Set up this laptop: the guide's steps
# default: on
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  pacman -Q ttf-ms-win11-auto >/dev/null 2>&1 || { echo "ttf-ms-win11-auto isn't installed"; return 1; }
  return 0
}

apply() {
@aur ttf-ms-win11-auto
}
