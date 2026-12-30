# title: intel-run (pins an app to the Intel GPU)
# section: Graphics: which GPU runs what
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  same_as "$(F intel-run)" ~/.local/bin/intel-run
}

apply() {
install -Dm755 $R/intel-run ~/.local/bin/intel-run
}
