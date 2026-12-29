# title: Built-in mic without static (its volume starts far too high)
# section: Mic: static and fan noise
# default: on
# after: In Discord's voice settings, turn Automatic Gain Control off: it can turn the mic back up.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# 100% is +60 dB on this laptop, so everything clips. Up to 30% is left alone: that's your own choice.
# Only the built-in mic: a headset in the jack is the same device with another port, and keeps its own level.
check() {
  local v
  v=$(LC_ALL=C pactl list sources 2>/dev/null | awk '/^\tName: /{on = $2 ~ /^alsa_input\.pci-0000_00_1f\.3\./} on && /^\tVolume:/{match($0, /[0-9]+%/); v = substr($0, RSTART, RLENGTH - 1)} on && /Active Port: analog-input-internal-mic/{print v; exit}')
  [ -z "$v" ] || [ "$v" -le 30 ] && return 0
  echo "the built-in mic is at $v%, which gives static"; return 1
}

apply() {
LC_ALL=C pactl list sources | awk '/^\tName: /{n = $2} n ~ /^alsa_input\.pci-0000_00_1f\.3\./ && /Active Port: analog-input-internal-mic/{print n; exit}' | xargs -r -I{} pactl set-source-volume {} 20%
}
