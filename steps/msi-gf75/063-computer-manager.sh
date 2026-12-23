# title: Computer Manager: the MSI Center replacement (power modes, Cooler Boost, charge limit, camera, keyboard light, speaker tuning, panel widget)
# section: Fans, power modes, battery (MSI Center replacement)
# default: on
# after: Add the panel widget: right-click the panel, Add Widgets, Computer Manager. computerctl --help shows what it does in a terminal.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# The app is installed already, or you wouldn't be reading this; this step switches its service on. New versions: System update.
check() {
  need_on computer-manager.service
}

apply() {
sudo systemctl enable --now computer-manager.service
}
