# title: Computer Manager's service is on (power modes and readings on its pages)
# section: Computer Manager
# default: on
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_on computer-manager.service
}

apply() {
sudo systemctl enable --now computer-manager.service
}
