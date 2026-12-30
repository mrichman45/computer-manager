# Build from this checkout:  makepkg -si
pkgname=computer-manager
pkgver=1.2.13
pkgrel=1
pkgdesc="Settings, setup and hardware tests for our CachyOS computers: power modes, fans, charging, keyboard lighting and graphics (Lenovo Legion and V14, MSI GF75), one-button setup from each computer's guide, stability tests and updates; app and Plasma widget"
arch=(x86_64)
url="https://github.com/mrichman45/computer-manager"
license=(GPL-3.0-or-later)
depends=(python systemd glib2 plasma-workspace qt6-declarative polkit)
# Built in since 1.2.0, so no longer needed: stress-ng, memtester, glmark2, smartmontools (stability tests: cm-stress and
# checkup/smart.py), pacman-contrib (checkupdates, paccache), pciutils, v4l-utils, mesa-utils (checks), jq, libnotify, kdialog,
# nvidia-prime (Legion scripts), hunspell-en_us (an English word list comes with it); kde-cli-tools comes with Plasma.
optdepends=('git: updates for Computer Manager itself, and sharing the guides'
            'konsole: the window updates run in'
            'fwupd: look for firmware updates'
            'libpulse: Legion, headset switching and the music visualizer'
            'kscreen: refresh rate and adaptive refresh rate (Fn+R on the Legion)'
            'spectacle: Legion, Fn+PrtSc'
            'power-profiles-daemon: keeps the KDE power slider in step on laptops other than the Legion'
            'hunspell-es_any: Legion keyboard filter, Spanish words (any hunspell dictionary adds its language)'
            'lenovolegionlinux-dkms: the Legion driver (or lenovolegionlinux-dkms-git); most settings on a Legion need it')
# its names before 1.0.0, and Checkup, which is part of it now
conflicts=(laptop-control legion-control checkup)
replaces=(laptop-control legion-control checkup)
options=(!strip !debug)
install=computer-manager.install
makedepends=(gcc)
source=()

build() {
  cd "$startdir"
  make build
}

package() {
  cd "$startdir"
  make install DESTDIR="$pkgdir" PREFIX=/usr
}
