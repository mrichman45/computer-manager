# Build from this checkout:  makepkg -si
pkgname=legion-control
pkgver=0.1.0
pkgrel=1
pkgdesc="Lenovo Vantage replacement for the Legion Pro 7: power modes, fans, charging, overdrive, key and touchpad switches, graphics mode; app and Plasma widget"
arch=(any)
url="https://github.com/mrichman45/legion-control"
license=(GPL-3.0-or-later)
depends=(python systemd glib2 plasma-workspace qt6-declarative kirigami qqc2-desktop-style)
optdepends=('lenovolegionlinux-dkms: the Legion driver (or lenovolegionlinux-dkms-git); most settings need it')
install=legion-control.install
source=()

package() {
  cd "$startdir"
  make install DESTDIR="$pkgdir" PREFIX=/usr
}
