# title: MSI fan, power and battery driver (full msi-ec, built for this laptop)
# section: Fans, power modes, battery (MSI Center replacement)
# after: Restart so the new driver replaces the kernel's own. Then: cat /sys/devices/platform/msi-ec/fw_version
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  local v=0.19 f e=/sys/devices/platform/msi-ec
  need_pkgs dkms clang llvm lld "$(cat "/usr/lib/modules/$(uname -r)/pkgbase" 2>/dev/null || echo linux-cachyos)-headers" || return 1
  for f in msi-ec.c ec_memory_configuration.h Makefile dkms.conf; do
    cmp -s "$(F "$f")" "/usr/src/msi-ec-$v/$f" || { echo "the full msi-ec driver isn't installed"; return 1; }
  done
  [ "$(modinfo -F version msi_ec 2>/dev/null)" = "$v" ] || { echo "msi-ec $v isn't built for the running kernel"; return 1; }
  need_files /etc/modules-load.d/msi-ec.conf || return 1
  [ -r "$e/fw_version" ] && [ "$(cat /sys/module/msi_ec/version 2>/dev/null)" = "$v" ] || { echo "msi-ec isn't running: restart, then look at: sudo dmesg | grep msi_ec"; return 1; }
}

apply() {
sudo pacman -S --needed dkms clang llvm lld
sudo sh -c 'pacman -S --needed --noconfirm $(cat /usr/lib/modules/*/pkgbase | sort -u | sed "s/\$/-headers/")'
sudo sh -c 'if dkms status -m msi-ec -v 0.19 | grep -q .; then dkms remove -m msi-ec -v 0.19 --all; fi'
sudo rm -rf /usr/src/msi-ec-0.19
sudo install -Dm644 -t /usr/src/msi-ec-0.19 $R/msi-ec.c $R/ec_memory_configuration.h $R/Makefile $R/dkms.conf $R/LICENSE
sudo sh -c 'for k in /usr/lib/modules/*/build; do k=${k%/build}; dkms install -m msi-ec -v 0.19 -k "${k##*/}" || exit 1; done'
sudo sh -c 'echo msi-ec > /etc/modules-load.d/msi-ec.conf'
}
