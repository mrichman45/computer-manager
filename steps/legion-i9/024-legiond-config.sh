# title: legiond: fan, CPU and GPU control off (the firmware runs the fans)
# section: Enable legiond (automatic fan profiles)
# when: [ -d /usr/share/legion_linux ] || [ -d /etc/legion_linux ]
# capture: /etc/legion_linux/*
# manual: Nothing to do in legion_gui: since the 2026-12 motherboard replacement the controller drops the temperature points of legiond's curves, so the firmware's own curves run the fans (legion-system adds the fan boost in red mode).
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  [ -f /etc/legion_linux/legiond.ini ] || { echo "legiond has no config in /etc/legion_linux"; return 1; }
  grep -qE '^\s*fan_control\s*=\s*false' /etc/legion_linux/legiond.ini || { echo "legiond's fan control is on (its curves lose their temperature points on this board, so the fans run near the top even at idle)"; return 1; }
  grep -qE '^\s*cpu_control\s*=\s*false' /etc/legion_linux/legiond.ini || { echo "legiond's CPU control is on (it would lock the CPU at 2.2 GHz)"; return 1; }
  grep -qE '^\s*gpu_control\s*=\s*false' /etc/legion_linux/legiond.ini || { echo "legiond's GPU control is on (it only works with old drivers)"; return 1; }
}

apply() {
sudo [ -f /etc/legion_linux/legiond.ini ] || cp -rn /usr/share/legion_linux/. /etc/legion_linux/
sudo sed -i -E 's/^(\s*fan_control\s*=).*/\1false/; s/^(\s*cpu_control\s*=).*/\1 false/; s/^(\s*gpu_control\s*=).*/\1 false/' /etc/legion_linux/legiond.ini
sudo systemctl restart legiond.service
}
