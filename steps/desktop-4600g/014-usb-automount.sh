# title: USB drives open by themselves (Cinnamon)
# section: Auto-mount USB drives
# default: on
# when: command -v cinnamon-session >/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  [ "$(gsettings get org.cinnamon.desktop.media-handling automount 2>/dev/null)" = true ] || { echo "Cinnamon doesn't mount USB drives when they're plugged in"; return 1; }
  [ "$(gsettings get org.cinnamon.desktop.media-handling automount-open 2>/dev/null)" = true ] || { echo "Cinnamon doesn't open a window for a USB drive when it's plugged in"; return 1; }
}

apply() {
gsettings set org.cinnamon.desktop.media-handling automount true
gsettings set org.cinnamon.desktop.media-handling automount-open true
}
