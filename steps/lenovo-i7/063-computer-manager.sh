# title: Computer Manager: the Lenovo Vantage replacement (power modes, charge limit, USB charging, Fn lock, panel widget); removes the old Vantage if it's there
# section: Computer Manager (the Lenovo Vantage replacement)
# default: on
# after: Add the panel widget: right-click the panel, Add Widgets, Computer Manager. computerctl --help shows what it does in a terminal.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# The app is installed already, or you wouldn't be reading this; this step switches its service on. New versions: System update.
check() {
  need_on computer-manager.service || return 1
  [ ! -e /usr/lib/vantage ] && [ ! -e /usr/local/sbin/vantage-gpu-patch ] || { echo "the old Lenovo Vantage is still installed"; return 1; }
}

apply() {
sudo systemctl enable --now computer-manager.service
sudo computerctl remove-vantage
}
