# title: Update Computer icon on the desktop
# section: Updates with Cachy-Update
# default: on
# when: command -v cachy-update >/dev/null && command -v xdg-user-dir >/dev/null
# after: If Cinnamon says "Untrusted application launcher" the first time, click Trust and Launch.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  local f="$(xdg-user-dir DESKTOP)/update-computer.desktop"
  same_as "$(F update-computer.desktop)" "$f" || return
  [ -x "$f" ] || { echo "the Update Computer icon isn't marked as a program"; return 1; }
}

apply() {
install -Dm755 $R/update-computer.desktop "$(xdg-user-dir DESKTOP)/update-computer.desktop"
gio set "$(xdg-user-dir DESKTOP)/update-computer.desktop" metadata::trusted true
}
