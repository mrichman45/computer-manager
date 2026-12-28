# title: Mousewright: mice, keyboards, headsets and game controllers (with Pad Control, the DSX replacement, in its Controllers tab)
# section: 6. Gaming
# default: on
# after: Open Mousewright from the menu; controllers are in its Controllers tab. If Pad Control's old icon is still in the panel, right-click it and remove it.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# Mousewright is one file, mousewright.run, that installs itself in /usr/local. Pad Control has been part of it since 0.11.0:
# /usr/local/lib/pad-control is its service, not an old copy. Its settings stay in /etc/pad-control.

check() {
  command -v mousewright >/dev/null || { echo "Mousewright isn't installed"; return 1; }
  [ -e /usr/local/lib/pad-control/padctld ] || [ -e /usr/lib/pad-control/padctld ] ||
    { echo "$(mousewright --version 2>/dev/null) is from before the Controllers tab"; return 1; }
  ! pacman -Q pad-control >/dev/null 2>&1 || { echo "the old Pad Control package is still installed"; return 1; }
  need_user_on mousewright.service || return 1
  need_on pad-control.service || return 1
  [ ! -d ~/.local/share/plasma/plasmoids/org.padcontrol.widget ] ||
    { echo "an old copy of Pad Control's widget is in your home folder"; return 1; }
  systemctl is-enabled -q inputplumber.service 2>/dev/null &&
    { echo "InputPlumber is on and would fight Mousewright for the controller"; return 1; }
  grep -q "\"notify_user\": \"$USER\"" /etc/pad-control/config.json 2>/dev/null ||
    { echo "messages about controllers aren't set to go to you"; return 1; }
  return 0
}

apply() {
# The newest mousewright.run in Downloads, or the installed one again. It removes the Pad Control package itself.
bash $R/install-mousewright
rm -rf ~/.local/share/plasma/plasmoids/org.padcontrol.widget
sudo sh -c 'systemctl disable --now inputplumber.service 2>/dev/null; rm -f /etc/inputplumber/devices.d/59-xbox-*.yaml; true'
sudo systemctl enable --now pad-control.service
padctl set notify_user $USER
}
