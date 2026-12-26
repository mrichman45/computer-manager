# Build from this checkout:  makepkg -si
pkgname=computer-manager
pkgver=1.1.5
pkgrel=1
pkgdesc="Settings, setup and hardware tests for our CachyOS computers: power modes, fans, charging, keyboard lighting and graphics (Lenovo Legion and V14, MSI GF75), one-button setup from each computer's guide, stability tests and updates; app and Plasma widget"
arch=(any)
url="https://github.com/mrichman45/computer-manager"
license=(GPL-3.0-or-later)
depends=(python systemd glib2 plasma-workspace qt6-declarative polkit)
optdepends=('stress-ng: stability test, processor'
            'glmark2: stability test, graphics'
            'memtester: stability test, memory'
            'smartmontools: stability test, drives'
            'git: updates for Computer Manager itself, and sharing the guides'
            'pacman-contrib: list of waiting updates and clean-up of old packages'
            'konsole: the window updates run in'
            'fwupd: look for firmware updates'
            'kde-cli-tools: keeps the screen on during a stability test, and the laptop awake while its battery is calibrated'
            'pciutils: setup, some checks'
            'v4l-utils: setup, camera check'
            'mesa-utils: setup, graphics check'
            'hunspell-en_us: Legion keyboard filter, spelling check for badly worn keys'
            'jq: Legion, headset switching (with libpulse, libnotify and kdialog)'
            'libpulse: Legion, headset switching and the music visualizer'
            'libnotify: Legion, notices'
            'kdialog: Legion, weekly update reminder'
            'nvidia-prime: Legion, games on the RTX'
            'kscreen: refresh rate and adaptive refresh rate (Fn+R on the Legion)'
            'spectacle: Legion, Fn+PrtSc'
            'power-profiles-daemon: keeps the KDE power slider in step on laptops other than the Legion'
            'lenovolegionlinux-dkms: the Legion driver (or lenovolegionlinux-dkms-git); most settings on a Legion need it')
# its names before 1.0.0, and Checkup, which is part of it now
conflicts=(laptop-control legion-control checkup)
replaces=(laptop-control legion-control checkup)
options=(!strip !debug)
install=computer-manager.install
source=()

package() {
  cd "$startdir"
  make install DESTDIR="$pkgdir" PREFIX=/usr
}
