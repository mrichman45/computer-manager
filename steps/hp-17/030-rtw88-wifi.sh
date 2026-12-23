# title: Wi-Fi stays connected (RTL8822CE power saving off)
# section: Wi-Fi drops or slows down
# default: off
# when: lspci -d 10ec:c822 | grep -q .
# after: Reboot, or reload the driver: sudo modprobe -r rtw88_8822ce && sudo modprobe rtw88_8822ce
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  same_as "$(F rtw88.conf)" /etc/modprobe.d/rtw88.conf
}

apply() {
sudo install -Dm644 $R/rtw88.conf /etc/modprobe.d/rtw88.conf
}
