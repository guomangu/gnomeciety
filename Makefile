.PHONY: build check package install-user uninstall-user dry-run
build:
	python3 -m compileall -q dd
	rm -rf build/usr
	python3 packaging/build.py build/usr /usr

check: build
	for file in extension/*.js; do node --check "$$file" || exit 1; done
	msgfmt --check -o /dev/null extension/po/en.po
	desktop-file-validate data/*.desktop
	python3 -m unittest discover -s tests -v
	python3 packaging/smoke.py

package: check
	mkdir -p dist
	cp build/distributed-desktops@example.org.shell-extension.zip dist/
	rpmbuild -bb --define "_tmppath $(CURDIR)/build" --define "_topdir $(CURDIR)/build/rpm" --define "stage $(CURDIR)/build/usr" packaging/distributed-desktops.spec
	cp build/rpm/RPMS/noarch/distributed-desktops-0.1.0-1*.rpm dist/
	cd dist && sha256sum *.rpm *.zip > SHA256SUMS

dry-run:
	python3 packaging/user.py preview
install-user:
	python3 packaging/user.py install
uninstall-user:
	python3 packaging/user.py uninstall
