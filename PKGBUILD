# Build from this checkout:  makepkg -si
pkgname=laptop-control
pkgver=0.11.4
pkgrel=1
pkgdesc="Lenovo Vantage and MSI Center replacement for the Legion Pro 7 16IRX8H, V14 G5 IRL and MSI GF75 Thin: power modes, fans, charging, overdrive, keyboard lighting, key and touchpad switches, graphics mode; app and Plasma widget"
arch=(any)
url="https://github.com/mrichman45/laptop-control"
license=(GPL-3.0-or-later)
depends=(python systemd glib2 plasma-workspace qt6-declarative)
optdepends=('hunspell-en_us: Legion keyboard filter, spelling check for badly worn keys'
            'jq: Legion, headset switching (with libpulse, libnotify and kdialog)'
            'libpulse: Legion, headset switching and the music visualizer'
            'libnotify: Legion, notices'
            'kdialog: Legion, weekly update reminder'
            'nvidia-prime: Legion, games on the RTX'
            'kscreen: refresh rate and adaptive refresh rate (Fn+R on the Legion)'
            'pacman-contrib: list of waiting updates and clean-up of old packages'
            'konsole: the window updates run in'
            'git: updates for Laptop Control itself'
            'fwupd: look for firmware updates'
            'spectacle: Legion, Fn+PrtSc'
            'power-profiles-daemon: keeps the KDE power slider in step on laptops other than the Legion'
            'lenovolegionlinux-dkms: the Legion driver (or lenovolegionlinux-dkms-git); most settings on a Legion need it')
conflicts=(legion-control)          # its name in 0.1.0
replaces=(legion-control)
install=laptop-control.install
source=()

package() {
  cd "$startdir"
  make install DESTDIR="$pkgdir" PREFIX=/usr
}
