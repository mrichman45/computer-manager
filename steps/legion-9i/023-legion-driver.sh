# title: LenovoLegionLinux: fan speeds, temperatures and power modes
# section: Power modes and the Legion driver
# after: Restart, then check that Fn+Q still changes the power mode. If the modes are gone: sudo pacman -Rns lenovolegionlinux-dkms-git
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# Only the driver. legiond (lenovolegionlinux-git) sets fan curves, which this model's driver can't do.
check() {
  need_pkgs dkms clang llvm lld lm_sensors || return 1
  { pacman -Q lenovolegionlinux-dkms-git || pacman -Q lenovolegionlinux-dkms; } >/dev/null 2>&1 || { echo "the Legion driver (lenovolegionlinux-dkms-git) isn't installed"; return 1; }
}

apply() {
sudo pacman -S --needed base-devel dkms clang llvm lld lm_sensors
@aur lenovolegionlinux-dkms-git
}
