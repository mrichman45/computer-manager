# title: Base packages, and both kernels with their NVIDIA modules
# section: Which kernel
# after: Restart. The newest kernel starts by itself; LTS is the spare in the Limine menu.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# The newest kernel comes first here: the speaker driver similar 2025 Legions need first came with 7.3. LTS stays as the way out.
check() {
  need_pkgs base-devel linux-cachyos linux-cachyos-headers linux-cachyos-nvidia-open linux-cachyos-lts linux-cachyos-lts-headers linux-cachyos-lts-nvidia-open \
    power-profiles-daemon switcheroo-control snap-pac sof-firmware linux-firmware kdeconnect || return 1
  need_on switcheroo-control || return 1
  systemctl is-enabled -q power-profiles-daemon 2>/dev/null || systemctl is-active -q power-profiles-daemon || { echo "power-profiles-daemon isn't running"; return 1; }
}

apply() {
sudo pacman -S --needed base-devel linux-cachyos linux-cachyos-headers linux-cachyos-nvidia-open linux-cachyos-lts linux-cachyos-lts-headers linux-cachyos-lts-nvidia-open
sudo pacman -S --needed power-profiles-daemon switcheroo-control snap-pac sof-firmware linux-firmware kdeconnect
sudo systemctl enable --now power-profiles-daemon switcheroo-control
}
