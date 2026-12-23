# title: Computer Manager: the Lenovo Vantage replacement (power modes, full-speed fans, charging, overdrive, key locks, touchpad, graphics mode, camera switch, RTX HDMI audio, keyboard filter, Lenovo keys, keyboard lighting, panel widget) and the Legion's power automation, headset switching and GPU tools; removes the old Vantage and its GPU patch
# section: Computer Manager (the Lenovo Vantage replacement)
# default: on
# after: Add the panel widget: right-click the panel, Add Widgets, Computer Manager. computerctl --help shows what it does in a terminal.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# The app is installed already, or you wouldn't be reading this; this step switches its service on. New versions: System update.
check() {
  need_on computer-manager.service || return 1
  local f left=()
  for f in /usr/local/bin/{legion-system,legion-power,legion-fn,webcam} /etc/systemd/system/{legion-system,key-debounce}.service \
           /etc/pacman.d/hooks/90-legion-reload.hook ~/.local/bin/legion-session ~/.config/systemd/user/legion-session.service \
           ~/.local/bin/keyfx /etc/udev/rules.d/71-keyfx-keyboard.rules; do
    [ ! -e "$f" ] || left+=("$(basename "$f")")
  done
  [ -e /var/lib/computer-manager/legion-system-transferred ] && [ -e ~/.local/state/computer-manager/session-transferred ] &&
    [ -e ~/.local/state/computer-manager/light-transferred ] && [ ${#left[@]} -eq 0 ] ||
    { echo "not moved into Computer Manager yet: ${left[*]:-the Legion services}"; return 1; }
  [ ! -e /usr/lib/vantage ] && [ ! -e /usr/local/sbin/vantage-gpu-patch ] || { echo "the old Lenovo Vantage is still installed"; return 1; }
}

apply() {
sudo systemctl enable --now computer-manager.service
computerctl transfer
sudo computerctl remove-vantage
}
