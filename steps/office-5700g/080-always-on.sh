# title: Runs for weeks without a restart (kernel updates don't break it, never sleeps)
# section: 16. Updates and staying stable
# default: on
# check-as: root
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs kernel-modules-hook || return 1
  need_on linux-modules-cleanup.service fstrim.timer || return 1
  local t awake=()
  for t in sleep.target suspend.target hibernate.target hybrid-sleep.target; do
    [ "$(systemctl is-enabled "$t" 2>/dev/null)" = masked ] || awake+=("$t")
  done
  [ ${#awake[@]} -eq 0 ] || { echo "can still sleep: ${awake[*]}"; return 1; }
}

apply() {
sudo pacman -S --needed kernel-modules-hook
sudo systemctl daemon-reload
sudo systemctl enable linux-modules-cleanup.service fstrim.timer
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
}
