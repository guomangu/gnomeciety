.PHONY: check-ui native build check check-session package install-user uninstall-user dry-run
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
	python3 packaging/pair_smoke.py

check-session: build
	python3 packaging/session.py

package: check
	mkdir -p dist
	cp build/distributed-desktops@example.org.shell-extension.zip dist/
	rpmbuild -bb --define "_tmppath $(CURDIR)/build" --define "_topdir $(CURDIR)/build/rpm" --define "stage $(CURDIR)/build/usr" packaging/distributed-desktops.spec
	cp build/rpm/RPMS/$$(uname -m)/distributed-desktops-0.4.0-1*.$$(uname -m).rpm dist/
	cd dist && sha256sum distributed-desktops-0.4.0-1*.$$(uname -m).rpm distributed-desktops@example.org.shell-extension.zip > SHA256SUMS

dry-run: native
	python3 packaging/user.py preview
install-user: native
	python3 packaging/user.py install
uninstall-user:
	python3 packaging/user.py uninstall

PREFS_TEST = GI_TYPELIB_PATH=/usr/lib64/gnome-shell/girepository-1.0 LD_LIBRARY_PATH=/usr/lib64/gnome-shell GSETTINGS_BACKEND=memory gjs -m tests/prefs-smoke.js
check-ui: build
	$(PREFS_TEST)
