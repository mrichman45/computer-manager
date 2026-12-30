# Computer Manager: make install [PREFIX=/usr] [DESTDIR=...]
PREFIX ?= /usr
DESTDIR ?=
VERSION ?= $(shell sed -n 's/^pkgver=//p' PKGBUILD)
LIB = $(DESTDIR)$(PREFIX)/lib/computer-manager
SHARE = $(DESTDIR)$(PREFIX)/share
WIDGET = $(SHARE)/plasma/plasmoids/org.laptopcontrol.widget

CC ?= cc

# the built-in processor, memory and graphics tests (instead of stress-ng, memtester and glmark2)
build: app/cm-stress

app/cm-stress: app/native/cm-stress.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -O2 -Wall -pthread -o $@ $< $(LDFLAGS) -ldl

install: build
	install -Dm755 app/computerctld $(LIB)/computerctld
	install -Dm755 app/cm-stress $(LIB)/cm-stress
	install -Dm644 app/hw.py $(LIB)/hw.py
	install -Dm644 app/limits.py $(LIB)/limits.py
	install -Dm644 app/moves.py $(LIB)/moves.py
	install -Dm644 -t $(LIB) app/lighting.py app/games.py app/info.py app/desk.py app/macros.py app/tuning.py app/automation.py app/power.py app/session.py app/moved.py app/calibration.py app/cpustat.py
	install -Dm755 app/auto-close $(LIB)/auto-close
	install -Dm755 app/computer-manager-session $(LIB)/computer-manager-session
	install -Dm644 data/computer-manager-session.service $(DESTDIR)$(PREFIX)/lib/systemd/user/computer-manager-session.service
	install -d $(DESTDIR)$(PREFIX)/lib/systemd/user/graphical-session.target.wants
	ln -sf ../computer-manager-session.service $(DESTDIR)$(PREFIX)/lib/systemd/user/graphical-session.target.wants/computer-manager-session.service
	install -Dm755 -t $(LIB)/legion app/legion/webcam app/legion/rtx-hdmi-audio app/legion/key-debounce app/legion/legion-fn \
	  app/legion/keyboard-light app/legion/macro-keys app/legion/gpu-tuning
	install -Dm755 -t $(LIB)/legion app/legion/legion-session app/legion/pw-json \
	  app/legion/gpu-run app/legion/game-gpu app/legion/steam-gpu app/legion/gpu-app
	install -Dm644 app/legion/other-legion $(LIB)/legion/other-legion
	install -Dm644 -t $(LIB)/legion/words app/legion/words/en_US.dic app/legion/words/en_US.aff app/legion/words/COPYING
	install -Dm755 app/computer-manager-job $(LIB)/computer-manager-job
	install -Dm644 -t $(DESTDIR)$(PREFIX)/lib/systemd/system data/legion/computer-manager-debounce.service data/legion/computer-manager-job@.service \
	  data/legion/computer-manager-macros.service data/legion/computer-manager-gpu.service
	install -Dm644 -t $(DESTDIR)$(PREFIX)/share/libalpm/hooks data/legion/90-computer-manager-legion.hook
	install -Dm644 -t $(DESTDIR)$(PREFIX)/lib/udev/rules.d data/legion/72-computer-manager-legion.rules
	printf '%s\n' '$(VERSION)' > VERSION.tmp
	install -Dm644 VERSION.tmp $(LIB)/VERSION
	rm -f VERSION.tmp
	install -Dm755 app/computerctl $(DESTDIR)$(PREFIX)/bin/computerctl
	install -Dm755 app/computer-manager $(DESTDIR)$(PREFIX)/bin/computer-manager
	# the names from before 1.0.0 keep working
	ln -sf computerctl $(DESTDIR)$(PREFIX)/bin/laptopctl
	ln -sf computer-manager $(DESTDIR)$(PREFIX)/bin/laptop-control
	ln -sf computer-manager $(DESTDIR)$(PREFIX)/bin/checkup
	install -Dm755 app/checkup-cli $(DESTDIR)$(PREFIX)/bin/checkup-cli
	# setup, guides and tests (Checkup until 1.0.0)
	install -Dm644 -t $(LIB)/checkup app/checkup/*.py
	install -Dm755 app/checkup-root $(LIB)/checkup-root
	install -Dm644 data/org.computermanager.setup.policy $(SHARE)/polkit-1/actions/org.computermanager.setup.policy
	install -Dm644 machines.json $(SHARE)/computer-manager/machines.json
	install -Dm644 -t $(SHARE)/computer-manager/guides guides/*.md
	install -Dm755 tools/er-save-manager-update $(SHARE)/computer-manager/tools/er-save-manager-update
	install -Dm755 tools/aur-patched $(DESTDIR)$(PREFIX)/bin/aur-patched
	cp -a --no-preserve=ownership tools/legion $(SHARE)/computer-manager/tools/
	cp -a --no-preserve=ownership steps $(SHARE)/computer-manager/
	install -Dm644 -t $(SHARE)/computer-manager/app app/qml/*.qml
	install -Dm644 data/computer-manager.service $(DESTDIR)$(PREFIX)/lib/systemd/system/computer-manager.service
	install -Dm644 data/computer-manager.desktop $(SHARE)/applications/computer-manager.desktop
	install -Dm644 plasmoid/metadata.json $(WIDGET)/metadata.json
	install -Dm644 plasmoid/contents/ui/main.qml $(WIDGET)/contents/ui/main.qml
	install -Dm644 LICENSE $(SHARE)/licenses/computer-manager/LICENSE

test: build
	python3 -m unittest discover -s tests -v
	bash -n computer-manager.install

# loads the app and the widget offscreen with stub KDE modules and takes screenshots (needs PySide6)
qmltest:
	python3 tests/qml/render.py

.PHONY: build install test qmltest
