#!/usr/bin/env bash
# Build the PyInstaller bundle and wrap it as a .deb (plus a portable .tar.gz).
#   bash packaging/linux/build_deb.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"

VERSION="$("$PYTHON" -c 'import desktop_cat; print(desktop_cat.__version__)')"
ARCH="$(dpkg --print-architecture)"
PKG="build/deb/desktop-cat_${VERSION}_${ARCH}"

echo "==> PyInstaller bundle"
"$PYTHON" -m PyInstaller --noconfirm --clean --distpath dist --workpath build/pyinstaller packaging/desktop-cat.spec

echo "==> Staging $PKG"
rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/opt/desktop-cat" "$PKG/usr/bin" "$PKG/usr/share/applications"
cp -a dist/desktop-cat/. "$PKG/opt/desktop-cat/"
ln -s /opt/desktop-cat/desktop-cat "$PKG/usr/bin/desktop-cat"
install -m 644 packaging/linux/desktop-cat.desktop "$PKG/usr/share/applications/desktop-cat.desktop"
for size in 48 128 256 512; do
  dir="$PKG/usr/share/icons/hicolor/${size}x${size}/apps"
  mkdir -p "$dir"
  install -m 644 "assets/icon-${size}.png" "$dir/desktop-cat.png"
done
mkdir -p "$PKG/usr/share/doc/desktop-cat"
install -m 644 README.md "$PKG/usr/share/doc/desktop-cat/README.md"

INSTALLED_KB="$(du -sk "$PKG" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<CONTROL
Package: desktop-cat
Version: ${VERSION}
Section: games
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_KB}
Depends: libc6 (>= 2.31), libegl1, libgl1, libfontconfig1, libdbus-1-3, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-shape0, libxcb-xfixes0, libxcb-xkb1
Maintainer: Desktop Cat <noreply@users.noreply.github.com>
Homepage: https://github.com/jaisudhakar/desktop-cat
Description: playful cat that lives on your desktop
 A little cat walks along your taskbar, naps, grooms, chases a yarn
 ball or a laser dot, and eats the fish you drop for it. Pick it up
 and throw it, pet it, or adopt a whole clowder.
CONTROL

cat > "$PKG/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database -q /usr/share/applications || true; fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true; fi
exit 0
POSTINST
chmod 755 "$PKG/DEBIAN/postinst"

echo "==> dpkg-deb"
dpkg-deb --build --root-owner-group "$PKG" "dist/desktop-cat_${VERSION}_${ARCH}.deb"

echo "==> Portable tarball"
tar -C dist -czf "dist/desktop-cat_${VERSION}_linux_${ARCH}.tar.gz" desktop-cat

ls -lh dist/*.deb dist/*.tar.gz
