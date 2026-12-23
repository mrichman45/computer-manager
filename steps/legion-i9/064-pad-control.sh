# title: Pad Control: the DSX replacement (lightbar, adaptive triggers, Xbox mode, remaps, gyro, game profiles, panel widget)
# section: 6. Gaming
# default: on
# after: Add the panel widget: right-click the panel, Add Widgets, Pad Control. The menu entry "Pad Control" opens the same settings in a window; padctl --help for the terminal.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# Pad Control lives in its own repo (github.com/mrichman45/pad-control); this step builds and installs it.
SRC=$HOME/.local/src/pad-control

check() {
  pacman -Q pad-control >/dev/null 2>&1 || { echo "Pad Control isn't installed"; return 1; }
  if [ -f "$SRC/PKGBUILD" ]; then
    local want have
    want=$(bash -c '. "$1/PKGBUILD"; echo "$pkgver-$pkgrel"' _ "$SRC")
    have=$(pacman -Q pad-control | cut -d' ' -f2)
    [ "$want" = "$have" ] || { echo "installed $have, the checkout has $want"; return 1; }
  fi
  need_on pad-control.service || return 1
  [ ! -e /usr/local/lib/pad-control/padctld ] || { echo "the old copy in /usr/local is still there"; return 1; }
  [ ! -d ~/.local/share/plasma/plasmoids/org.padcontrol.widget ] ||
    { echo "an old copy of the widget in your home folder hides the installed one"; return 1; }
  systemctl is-enabled -q inputplumber.service 2>/dev/null &&
    { echo "InputPlumber is on and would fight Pad Control for the controller"; return 1; }
  grep -q "\"notify_user\": \"$USER\"" /etc/pad-control/config.json 2>/dev/null ||
    { echo "notifications aren't set to go to you"; return 1; }
  return 0
}

apply() {
if [ -d ~/.local/src/pad-control/.git ]; then git -C ~/.local/src/pad-control pull --ff-only; else git clone https://github.com/mrichman45/pad-control ~/.local/src/pad-control; fi
cd ~/.local/src/pad-control && makepkg -f --noconfirm
sudo sh -c 'pacman -U --noconfirm "$(ls -t $HOME/.local/src/pad-control/pad-control-*.pkg.tar.zst | head -1)"'
sudo rm -rf /usr/local/lib/pad-control /usr/local/bin/padctl /usr/local/bin/pad-control /usr/local/bin/pad-mode /usr/local/share/applications/pad-control.desktop /usr/local/share/applications/pad-mode-toggle.desktop /etc/systemd/system/pad-control.service /etc/modules-load.d/pad-control.conf
kpackagetool6 -t Plasma/Applet -r org.padcontrol.widget 2>/dev/null; true
sudo sh -c 'systemctl disable --now inputplumber.service 2>/dev/null; rm -f /etc/inputplumber/devices.d/59-xbox-*.yaml; true'
sudo install -d -m 2775 -g wheel /etc/pad-control
sudo systemctl daemon-reload
sudo systemctl enable --now pad-control.service
sudo padctl set notify_user $USER
sudo systemctl try-restart pad-control.service
}
