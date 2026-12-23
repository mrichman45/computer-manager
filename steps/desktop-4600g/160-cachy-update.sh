# title: Update notifier near the clock (Cachy-Update)
# section: Updates with Cachy-Update
# default: on
# after: Log out and back in so the update icon appears near the clock.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs cachy-update || return 1
  [ -e "$HOME/.config/autostart/arch-update-tray.desktop" ] || [ -e /etc/xdg/autostart/arch-update-tray.desktop ] || systemctl --user is-enabled -q arch-update-tray.service 2>/dev/null \
    || { echo "the update icon isn't set to start at login"; return 1; }
}

apply() {
sudo pacman -S --needed cachy-update
cachy-update --tray --enable
}
