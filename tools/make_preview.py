"""Render docs/poses.png (the picture in the README).

    python tools/make_preview.py
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter  # noqa: E402

from desktop_cat.palettes import PALETTES  # noqa: E402
from desktop_cat.render import Pose, draw_bubble, draw_cat, draw_effect, draw_fish, draw_laser, draw_yarn  # noqa: E402

POSES = [
    ("walk", dict(phase=0.8), "walks"),
    ("run", dict(phase=2.0, ears_back=True), "zoomies"),
    ("sit", dict(), "sits"),
    ("groom", dict(eyes="closed", mouth="tongue"), "grooms"),
    ("stretch", dict(), "stretches"),
    ("sleep", dict(eyes="closed"), "naps"),
    ("crouch", dict(eyes="wide", wiggle=2), "stalks"),
    ("air", dict(eyes="wide", angle=-18), "pounces"),
    ("held", dict(eyes="annoyed", ears_back=True), "gets picked up"),
    ("eat", dict(eyes="closed"), "eats"),
]


def main():
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    cell_w, cell_h, scale = 150, 120, 2
    cols = 5
    rows_poses = (len(POSES) + cols - 1) // cols
    width = cell_w * cols
    height = cell_h * rows_poses + 130
    img = QImage(width * scale, height * scale, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.scale(scale, scale)
    grad = QLinearGradient(0, 0, 0, height)
    grad.setColorAt(0, QColor("#dbeafe"))
    grad.setColorAt(1, QColor("#ede9fe"))
    p.fillRect(QRectF(0, 0, width, height), grad)

    font = QFont()
    font.setPixelSize(11)
    p.setFont(font)
    orange = PALETTES["orange"]
    for i, (kind, extra, label) in enumerate(POSES):
        cx = (i % cols) * cell_w + cell_w / 2
        cy = (i // cols) * cell_h + cell_h - 22
        p.save()
        p.translate(cx, cy)
        draw_cat(p, orange, Pose(kind=kind, tail=0.4, t=1.0, **extra))
        if kind == "eat":
            p.translate(44, -5)
            draw_fish(p, 26, bites=1)
        if kind == "sleep":
            draw_effect(p, "z", 30, -38, 1.0, 9, "z")
            draw_effect(p, "z", 40, -52, 0.8, 12, "Z")
        p.restore()
        p.setPen(QColor("#475569"))
        p.drawText(QRectF(cx - cell_w / 2, cy + 4, cell_w, 16), Qt.AlignmentFlag.AlignCenter, label)

    # bottom strip: every coat, plus toys
    base = cell_h * rows_poses + 105
    p.setPen(QColor(100, 116, 139, 90))
    p.drawLine(QPointF(20, base + 1), QPointF(width - 20, base + 1))
    keys = list(PALETTES)
    step = (width - 120) / len(keys)
    for i, key in enumerate(keys):
        p.save()
        p.translate(30 + step * i + step / 2, base)
        draw_cat(p, PALETTES[key], Pose(kind="sit", tail=-0.3 + 0.2 * i, t=i, blush=key == "calico",
                                        eyes="happy" if key == "calico" else "open"))
        p.restore()
    p.save()
    p.translate(width - 70, base - 14)
    draw_yarn(p, 13, 30, QColor("#e0567a"))
    p.restore()
    p.save()
    p.translate(width - 30, base - 40)
    draw_laser(p, 6, 0.6)
    p.restore()
    p.save()
    p.translate(30 + step * 5 + step / 2, base)
    draw_effect(p, "heart", 16, -70, 1.0, 9)
    p.restore()
    draw_bubble(p, 30 + step * 1 + step / 2 + 8, base - 70, "Meow!")
    p.end()

    out = ROOT / "docs" / "poses.png"
    out.parent.mkdir(exist_ok=True)
    img.save(str(out))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
