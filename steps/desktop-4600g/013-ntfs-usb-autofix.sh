# title: NTFS USB drives open even after Windows (in-use mark cleared automatically)
# section: USB drives that won't open after Windows
# default: on
# after: Unplug any NTFS stick and plug it in again.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs ntfsprogs || return 1
  same_as "$(F ntfs-usb-autofix@.service)" /etc/systemd/system/ntfs-usb-autofix@.service || return
  same_as "$(F 90-ntfs-usb-autofix.rules)" /etc/udev/rules.d/90-ntfs-usb-autofix.rules
}

apply() {
sudo pacman -S --needed ntfsprogs
sudo install -Dm644 $R/ntfs-usb-autofix@.service /etc/systemd/system/ntfs-usb-autofix@.service
sudo install -Dm644 $R/90-ntfs-usb-autofix.rules /etc/udev/rules.d/90-ntfs-usb-autofix.rules
sudo systemctl daemon-reload
sudo udevadm control --reload
}
