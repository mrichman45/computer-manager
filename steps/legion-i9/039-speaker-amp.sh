# title: Speaker amplifiers run by the kernel (old tas2781-fix removed)
# section: Speakers
# when: v=$(uname -r); [ "$(printf '%s\n' 6.18.57 "${v%%-*}" | sort -V | head -n1)" = 6.18.57 ]
# after: Shut down fully, wait 10 seconds and turn the laptop on (a restart isn't enough), then test the speakers.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# tas2781-fix reset both amplifiers and set them up by hand. Since 6.18.57 the kernel loads Lenovo's
# factory calibration itself, and that reset would throw it away. Its own --uninstall isn't used: it
# also deletes audio_disable_powersave.conf, which keeps the speakers from going silent when idle.
check() {
  for f in /usr/local/bin/tas2781-fix /etc/systemd/system/tas2781-fix.service /etc/systemd/user/tas2781-fix.service; do
    [ -e "$TEST_ROOT$f" ] && { echo "the old speaker workaround (tas2781-fix) is still installed"; return 1; }
  done
  same_as "$(F audio_disable_powersave.conf)" "$TEST_ROOT/etc/modprobe.d/audio_disable_powersave.conf"
}

apply() {
systemctl --user disable --now tas2781-fix.service 2>/dev/null; true
sudo systemctl stop tas2781-fix.service 2>/dev/null; true
sudo rm -f /etc/systemd/system/tas2781-fix.service /etc/systemd/user/tas2781-fix.service /usr/local/bin/tas2781-fix
sudo rm -f /etc/wireplumber/wireplumber.conf.d/51-disable-suspension.conf
sudo find /etc/polkit-1/rules.d -name '10-tas2781-fix-*.rules' -delete
sudo install -Dm644 $R/audio_disable_powersave.conf /etc/modprobe.d/audio_disable_powersave.conf
sudo systemctl daemon-reload
systemctl --user daemon-reload
}
