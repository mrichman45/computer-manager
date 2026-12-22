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
	install -Dm644 app/limits.py $(LIB)/limits.py
	install -Dm644 app/moves.py $(LIB)/moves.py
	install -Dm644 app/lighting.py $(LIB)/lighting.py
	install -Dm755 -t $(LIB)/legion app/legion/webcam app/legion/rtx-hdmi-audio app/legion/key-debounce app/legion/legion-fn \
	  app/legion/keyboard-light
	install -Dm755 -t $(LIB)/legion app/legion/legion-system app/legion/legion-power app/legion/legion-session \
	  app/legion/gpu-run app/legion/game-gpu app/legion/steam-gpu app/legion/gpu-app
	install -Dm755 app/laptop-control-job $(LIB)/laptop-control-job
	install -Dm644 -t $(DESTDIR)$(PREFIX)/lib/systemd/system data/legion/laptop-control-debounce.service data/legion/laptop-control-job@.service \
	  data/legion/legion-system.service
	install -Dm644 -t $(DESTDIR)$(PREFIX)/lib/systemd/user data/legion/laptop-control-fn.service data/legion/legion-session.service \
	  data/legion/laptop-control-light.service
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/libalpm/hooks data/legion/90-laptop-control-legion.hook
	install -Dm644 -t $(DESTDIR)$(PREFIX)/lib/udev/rules.d data/legion/72-laptop-control-legion.rules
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
