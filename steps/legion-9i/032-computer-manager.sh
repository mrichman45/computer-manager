# title: Computer Manager: its service, headset switching, Lenovo keys and the GPU commands
# section: Computer Manager on this laptop
# after: Add the panel widget: right-click the panel, Add Widgets, Computer Manager.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_on computer-manager.service || return 1
  local t
  for t in gpu-run game-gpu steam-gpu gpu-app; do [ -x ~/.local/bin/$t ] || { echo "the command $t is missing"; return 1; }; done
  grep -qs '"legion_session": true' ~/.config/computer-manager/session.json || { echo "headset switching and Steam's GPU rule are off"; return 1; }
}

apply() {
sudo systemctl enable --now computer-manager.service
mkdir -p ~/.local/bin
for t in gpu-run game-gpu steam-gpu gpu-app; do ln -sfn /usr/lib/computer-manager/legion/$t ~/.local/bin/$t; done
computerctl set legion_session on
computerctl set lenovo_keys on
}
