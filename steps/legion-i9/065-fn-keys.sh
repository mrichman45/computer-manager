# title: Fn+F9 opens btop, Fn+F12 opens one calculator
# section: Lenovo Fn keys and on-screen display
# default: on
# after: The other Lenovo keys and their pop-ups are in Computer Manager now ("Lenovo keys"). Its keyboard lighting has Fn+Space, Fn+F9 (btop) and Fn+F11; Fn+F12 is left to Plasma's KCalc shortcut.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  # Computer Manager's keyboard lighting owns Fn+F9/F12: btop, and no second calculator next to Plasma's KCalc shortcut
  python3 "$(F light-fn-keys)" --check || return
  [ ! -e /usr/local/bin/kcalc ] && [ ! -e /usr/local/bin/kcalc-once ] || { echo "the withdrawn KCalc wrapper is still installed"; return 1; }
}

apply() {
sudo rm -f /usr/local/bin/kcalc /usr/local/bin/kcalc-once
! grep -qs 'kcalc-once' ~/.local/share/applications/org.kde.kcalc.desktop || rm -f ~/.local/share/applications/org.kde.kcalc.desktop
python3 $R/light-fn-keys
}
