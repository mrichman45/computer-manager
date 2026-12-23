# title: Webcam Switch: turn the camera on and off from the panel (stays off after a reboot)
# section: Webcam Switch (software camera switch)
# default: off
# after: Add the panel widget: right-click the panel, Add Widgets, Webcam Switch. Click it to switch the camera; a red slash means off. In the terminal: webcam status, sudo webcam on, sudo webcam off.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  same_as "$(F webcam)" /usr/local/bin/webcam || return
  same_as "$(F 90-webcam-switch.rules)" /etc/udev/rules.d/90-webcam-switch.rules || return
  # -k: ignore a cached password, so this passes only with the no-password rule
  sudo -k -n /usr/local/bin/webcam state >/dev/null 2>&1 || { echo "the sudo rule that lets the widget switch the camera is missing"; return 1; }
  local want have
  want=$(sed -n 's/.*"Version": "\([^"]*\)".*/\1/p' "$(F plasmoid/metadata.json)")
  have=$(sed -n 's/.*"Version": "\([^"]*\)".*/\1/p' ~/.local/share/plasma/plasmoids/org.webcamswitch.widget/metadata.json 2>/dev/null)
  [ -n "$have" ] || { echo "the Webcam Switch widget isn't installed"; return 1; }
  [ "$want" = "$have" ] || { echo "the widget is out of date ($have installed, $want in the repo)"; return 1; }
  return 0
}

apply() {
sudo install -Dm755 $R/webcam /usr/local/bin/webcam
sudo install -Dm644 $R/90-webcam-switch.rules /etc/udev/rules.d/90-webcam-switch.rules
sudo visudo -cf $R/sudoers && install -Dm440 $R/sudoers /etc/sudoers.d/webcam
sudo udevadm control --reload
kpackagetool6 -t Plasma/Applet -u $R/plasmoid 2>/dev/null || kpackagetool6 -t Plasma/Applet -i $R/plasmoid
}
