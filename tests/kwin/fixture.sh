#!/bin/bash
set -eu
mkdir -p build/kwin/fixture/kwin/plugins
p=${DD_KWIN_SDK:-/usr}
d=build/kwin
flags="-I$d -I$p/include/KF6/KConfigCore -I$p/include/KF6/KConfig -I$p/include/qt6/QtWidgets -I$p/include/qt6/QtQml -I$p/include/kwin -I$p/include/KWayland -I$p/include/qt6 -I$p/include/qt6/QtCore -I$p/include/qt6/QtGui"
$p/lib64/qt6/libexec/moc $flags tests/kwin/fixture.cpp -o $d/fixture.moc
${CXX:-g++} -std=c++23 -fno-access-control -fPIC -shared $flags tests/kwin/fixture.cpp -o $d/fixture/kwin/plugins/ddfixture.so -l:libkwin.so.6 -l:libKWaylandClient.so.6 -l:libwayland-client.so.0 -l:libQt6Core.so.6 -l:libQt6Gui.so.6
