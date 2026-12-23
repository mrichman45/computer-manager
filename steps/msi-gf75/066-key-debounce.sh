# title: Keyboard filter: no more double letters from worn switches, on any keyboard you connect
# section: Keyboards that type letters twice
# default: on
# after: Every plugged-in or paired keyboard now types through a virtual one, "NAME (filtered)"; the laptop's own keyboard is left alone. A letter still doubles: sudo systemctl kill -s USR1 key-debounce; then journalctl -u key-debounce -n 20. To go back: sudo systemctl disable --now key-debounce. If you turned on Plasma's Bounce keys for this, turn it off (System Settings, Accessibility, Keyboard Filters).
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  same_as "$(F key-debounce)" /usr/local/bin/key-debounce || return
  same_as "$(F key-debounce.service)" /etc/systemd/system/key-debounce.service || return
  [ ! -e /etc/systemd/system/g613-debounce.service ] || { echo "the older G613-only filter is still installed"; return 1; }
  need_on key-debounce.service
}

apply() {
sudo systemctl disable --now g613-debounce.service 2>/dev/null || true
sudo rm -f /etc/systemd/system/g613-debounce.service /usr/local/bin/g613-debounce
sudo install -Dm755 $R/key-debounce /usr/local/bin/key-debounce
sudo install -Dm644 $R/key-debounce.service /etc/systemd/system/key-debounce.service
sudo systemctl daemon-reload
sudo systemctl enable key-debounce.service
sudo systemctl restart key-debounce.service
}
