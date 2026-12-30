# title: Built-in mic and dock mic: fan and keyboard noise removed
# section: Sound
# default: off
# after: Quit Discord from its tray icon and start it again.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# Off by default: listen to the plain mic first. Session automation writes the filters, with this laptop's own mic in them.
check() {
  need_pkgs noise-suppression-for-voice || return 1
  need_files ~/.config/pipewire/pipewire.conf.d/99-noise-cancel.conf
}

apply() {
sudo pacman -S --needed noise-suppression-for-voice
systemctl --user restart computer-manager-session.service
}
