# title: Sound, camera and Lenovo keys all have their Linux driver
# section: Lenovo's Windows drivers on Linux
# default: manual
# manual: Update the system and reboot first. If it's still missing, run: sudo dmesg | grep -iE 'snd|uvc|ideapad' and look at the last lines.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  local bad=() d cam=
  # Senary SN6147 sound chip (answers as SN6140, 14f1:1f87); it only shows up here once a driver has it
  grep -qsi 'Vendor Id: 0x14f11f87' "$TEST_ROOT"/proc/asound/card*/codec* || bad+=("sound chip")
  [ -e "$TEST_ROOT/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00" ] || bad+=("Lenovo keys and battery limit")
  # switched off with Webcam Switch = not a fault
  if [ ! -e "$TEST_ROOT/var/lib/webcam-switch/off" ]; then
    for d in "$TEST_ROOT"/sys/class/video4linux/video*; do [ -e "$d" ] && cam=1; done
    [ -n "$cam" ] || bad+=("camera (is the shutter or camera key off?)")
  fi
  [ ${#bad[@]} -eq 0 ] && return 0
  local IFS=,; echo "no driver running for: ${bad[*]}"; return 1
}
