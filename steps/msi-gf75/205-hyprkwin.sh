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
  # Pull the latest code before every install, then install with Hyprland mode off.
  if [ -d "$HOME/hyprkwin-src/.git" ]; then
    git -C "$HOME/hyprkwin-src" pull --ff-only || return 1
  else
    git clone https://github.com/mrichman45/hyprkwin "$HOME/hyprkwin-src" || return 1
  fi
  (cd "$HOME/hyprkwin-src" && ./install.sh --off)
}
