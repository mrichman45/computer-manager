# title: HyprKWin (Hyprland-style tiling on KDE)
# section: Optional: HyprKWin tiling
# default: off
# after: Hyprland mode is still off. Open HyprKWin from the app menu to turn it on, then log out and back in once.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  [ -x "$HOME/.local/bin/hyprkwin" ] || { echo "HyprKWin isn't installed"; return 1; }
  return 0
}

apply() {
# The latest code before every install; Hyprland mode stays off.
if [ -d ~/hyprkwin-src/.git ]; then git -C ~/hyprkwin-src pull --ff-only; else git clone https://github.com/mrichman45/hyprkwin ~/hyprkwin-src; fi
cd ~/hyprkwin-src && ./install.sh --off
}
