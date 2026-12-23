# title: Wi-Fi stays connected (RTL8821CE power saving off)
# section: Wi-Fi drops or freezes the computer
# default: off
# when: lspci -d 10ec:c821 | grep -q .
# after: Switch the computer fully off and on again (a restart may keep the card's old state).
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  same_as "$(F rtw88.conf)" /etc/modprobe.d/rtw88.conf
}

apply() {
sudo install -Dm644 $R/rtw88.conf /etc/modprobe.d/rtw88.conf
}
