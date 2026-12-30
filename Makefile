.PHONY: check-rpm install-rpm check-ui native build check check-session package install-user uninstall-user dry-run
LAN_MOUSE_DIR ?= build/lan-mouse
VERSION := $(shell python3 -c 'from dd import __version__; print(__version__)')
RPMFILE = distributed-desktops-$(VERSION)-1$(shell rpm --eval '%{?dist}').$(shell uname -m).rpm
UUID := $(shell python3 -c 'import json; print(json.load(open("extension/metadata.json"))["uuid"])')
ZIP = $(UUID).shell-extension.zip
BUILD_RPM = rpmbuild -bb --define "_tmppath $(CURDIR)/build" --define "_topdir $(CURDIR)/build/rpm" --define "stage $(CURDIR)/build/usr" --define "extension_uuid $(UUID)"
export CARGO_TARGET_DIR := $(CURDIR)/target
native:
	cargo build --release --frozen --bin dd-preflight

build: native
	python3 -m compileall -q dd
	rm -rf build/usr
	python3 packaging/build.py build/usr /usr

check: build
	cargo test --frozen
	cargo fmt --check
	cargo clippy --frozen --all-targets -- -D warnings
	for file in extension/*.js; do node --check "$$file" || exit 1; done
	msgfmt --check -o /dev/null extension/po/en.po
	desktop-file-validate data/*.desktop
	$(PREFS_TEST) --import-only
	python3 -m unittest discover -s tests -v
	python3 packaging/smoke.py
	python3 packaging/check_verify.py
	python3 packaging/pair_smoke.py

check-session: build
	python3 packaging/session.py

package: check
	python3 packaging/build_pointer.py
	install -Dm755 build/kwin/kwin/plugins/ddpointer.so build/usr/libexec/distributed-desktops/private-qt/kwin/plugins/ddpointer.so
	install -Dm644 -t build/usr/share/doc/distributed-desktops/pointer native/ddpointer.cpp native/ddpointer.json packaging/build_pointer.py build/kwin/wayland_backend.h
	mkdir -p dist
	python3 packaging/publication.py build/$(ZIP)
	python3 packaging/lan_mouse.py "$(LAN_MOUSE_DIR)"
	$(BUILD_RPM) packaging/distributed-desktops.spec
	cp build/rpm/RPMS/$$(uname -m)/$(RPMFILE) dist/
	python3 packaging/verify.py archive dist/$(RPMFILE)
	cd dist && sha256sum $(RPMFILE) > SHA256SUMS

check-rpm:
	python3 packaging/verify.py installed

install-rpm:
	python3 packaging/verify.py install dist/$(RPMFILE)

dry-run: native
	python3 packaging/user.py preview
install-user: native
	python3 packaging/user.py install
uninstall-user:
	python3 packaging/user.py uninstall

PREFS_TEST = GI_TYPELIB_PATH=/usr/lib64/gnome-shell/girepository-1.0 LD_LIBRARY_PATH=/usr/lib64/gnome-shell GSETTINGS_BACKEND=memory gjs -m tests/prefs-smoke.js
check-ui: build
	$(PREFS_TEST)

.PHONY: essai-acer
essai-acer: check-rpm
	python3 -m recette.cli
