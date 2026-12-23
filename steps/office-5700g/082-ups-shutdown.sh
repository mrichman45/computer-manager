# title: Shuts down cleanly before the UPS battery runs out
# section: Very high uptime
# default: on
# when: upower -e 2>/dev/null | grep -qi ups
# after: Test it: pull the UPS's plug from the wall for half a minute. The computer should stay on, with a battery icon near the clock.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  local c=/etc/UPower/UPower.conf w
  for w in UsePercentageForPolicy=true PercentageLow=50 PercentageCritical=30 PercentageAction=20 CriticalPowerAction=PowerOff; do
    grep -q "^$w" $c || { echo "the computer would run the UPS battery down too far before shutting down"; return 1; }
  done
}

apply() {
sudo sed -i -E 's/^#?UsePercentageForPolicy=.*/UsePercentageForPolicy=true/; s/^#?PercentageLow=.*/PercentageLow=50.0/; s/^#?PercentageCritical=.*/PercentageCritical=30.0/; s/^#?PercentageAction=.*/PercentageAction=20.0/; s/^#?CriticalPowerAction=.*/CriticalPowerAction=PowerOff/' /etc/UPower/UPower.conf
sudo systemctl restart upower.service
}
