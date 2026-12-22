# Laptop Control: make install [PREFIX=/usr] [DESTDIR=...]
PREFIX ?= /usr
DESTDIR ?=
VERSION ?= $(shell sed -n 's/^pkgver=//p' PKGBUILD)
LIB = $(DESTDIR)$(PREFIX)/lib/laptop-control
SHARE = $(DESTDIR)$(PREFIX)/share
WIDGET = $(SHARE)/plasma/plasmoids/org.laptopcontrol.widget

install:
	install -Dm755 app/laptopctld $(LIB)/laptopctld
	install -Dm644 app/hw.py $(LIB)/hw.py
	printf '%s\n' '$(VERSION)' > VERSION.tmp
	install -Dm644 VERSION.tmp $(LIB)/VERSION
	rm -f VERSION.tmp
	install -Dm755 app/laptopctl $(DESTDIR)$(PREFIX)/bin/laptopctl
	install -Dm755 app/laptop-control $(DESTDIR)$(PREFIX)/bin/laptop-control
	install -Dm644 app/qml/Main.qml $(SHARE)/laptop-control/app/Main.qml
	install -Dm644 data/laptop-control.service $(DESTDIR)$(PREFIX)/lib/systemd/system/laptop-control.service
	install -Dm644 data/laptop-control.desktop $(SHARE)/applications/laptop-control.desktop
	install -Dm644 plasmoid/metadata.json $(WIDGET)/metadata.json
	install -Dm644 plasmoid/contents/ui/main.qml $(WIDGET)/contents/ui/main.qml
	install -Dm644 LICENSE $(SHARE)/licenses/laptop-control/LICENSE

test:
	python3 -m unittest discover -s tests -v

# loads the app and the widget offscreen with stub KDE modules and takes screenshots (needs PySide6)
qmltest:
	python3 tests/qml/render.py

.PHONY: install test qmltest
