# title: Restarts by itself after a freeze or crash; drive warnings and monthly data check
# section: Very high uptime
# default: on
# after: Restart once, when convenient, to arm the watchdog. Then sudo wdctl should name SP5100 TCO. In the BIOS, set Restore on AC/Power Loss to Power On: Computer Manager can't do that part.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs plasma-disks smartmontools || return 1
  same_as "$(F watchdog-driver.service)" /etc/systemd/system/watchdog-driver.service || return
  same_as "$(F watchdog.conf)" /etc/systemd/system.conf.d/watchdog.conf || return
  same_as "$(F 90-restart-after-crash.conf)" /etc/sysctl.d/90-restart-after-crash.conf || return
  need_on watchdog-driver.service btrfs-scrub@-.timer
}

apply() {
sudo pacman -S --needed plasma-disks smartmontools
sudo install -Dm644 $R/watchdog-driver.service /etc/systemd/system/watchdog-driver.service
sudo install -Dm644 $R/watchdog.conf /etc/systemd/system.conf.d/watchdog.conf
sudo install -Dm644 $R/90-restart-after-crash.conf /etc/sysctl.d/90-restart-after-crash.conf
sudo systemctl daemon-reload
sudo systemctl enable watchdog-driver.service btrfs-scrub@-.timer
sudo sysctl -q -p /etc/sysctl.d/90-restart-after-crash.conf
}
