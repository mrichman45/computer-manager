# Legion Control: make install [PREFIX=/usr] [DESTDIR=...]
PREFIX ?= /usr
DESTDIR ?=
VERSION ?= $(shell sed -n 's/^pkgver=//p' PKGBUILD)
LIB = $(DESTDIR)$(PREFIX)/lib/legion-control
SHARE = $(DESTDIR)$(PREFIX)/share
WIDGET = $(SHARE)/plasma/plasmoids/org.legioncontrol.widget

install:
	install -Dm755 app/legionctld $(LIB)/legionctld
	install -Dm644 app/hw.py $(LIB)/hw.py
	printf '%s\n' '$(VERSION)' > VERSION.tmp
	install -Dm644 VERSION.tmp $(LIB)/VERSION
	rm -f VERSION.tmp
	install -Dm755 app/legionctl $(DESTDIR)$(PREFIX)/bin/legionctl
	install -Dm755 app/legion-control $(DESTDIR)$(PREFIX)/bin/legion-control
	install -Dm644 app/qml/Main.qml $(SHARE)/legion-control/app/Main.qml
	install -Dm644 data/legion-control.service $(DESTDIR)$(PREFIX)/lib/systemd/system/legion-control.service
	install -Dm644 data/legion-control.desktop $(SHARE)/applications/legion-control.desktop
	install -Dm644 plasmoid/metadata.json $(WIDGET)/metadata.json
	install -Dm644 plasmoid/contents/ui/main.qml $(WIDGET)/contents/ui/main.qml
	install -Dm644 LICENSE $(SHARE)/licenses/legion-control/LICENSE

test:
	python3 -m unittest discover -s tests -v

# loads the app and the widget offscreen with stub KDE modules and takes screenshots (needs PySide6)
qmltest:
	python3 tests/qml/render.py

.PHONY: install test qmltest
