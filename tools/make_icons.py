"""Render the app icon (a cat face) to assets/ as PNGs and a multi-size .ico.

    python tools/make_icons.py
    DESKTOP_PET_EDITION=lion python tools/make_icons.py     # lion face, to assets/lion/
"""
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from desktop_cat.render import make_icon_image  # noqa: E402


def png_bytes(size: int) -> bytes:
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    make_icon_image(size).save(buf, "PNG")
    buf.close()
    return bytes(data)


def write_ico(path: Path, sizes):
    images = [(s, png_bytes(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, blob in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        blobs += blob
    path.write_bytes(header + entries + blobs)


def main():
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    out = ROOT / "assets"
    if os.environ.get("DESKTOP_PET_EDITION", "cat").strip().lower() == "lion":
        out = out / "lion"
    out.mkdir(exist_ok=True)
    for size in (48, 128, 256, 512):
        (out / f"icon-{size}.png").write_bytes(png_bytes(size))
    (out / "icon.png").write_bytes(png_bytes(256))
    write_ico(out / "icon.ico", (16, 24, 32, 48, 64, 128, 256))
    print(f"icons written to {out}")


if __name__ == "__main__":
    main()
