# title: Fingerprint reader in the power button
# section: Lenovo's Windows drivers on Linux
# default: on
# when: grep -qsE '^PRODUCT=(4f3/c8c|10a5/d805|27c6/659a)/' /sys/bus/usb/devices/*/uevent
# after: Add a finger: System Settings, Users, your name, Configure Fingerprint Authentication. Your password keeps working.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# The three readers in Lenovo's driver package: Elan 04f3:0c8c, FPC 10a5:d805, Goodix 27c6:659a.
# Models without a reader skip this step.
check() {
  need_pkgs fprintd || return 1
  return 0
}

apply() {
sudo pacman -S --needed fprintd
}
