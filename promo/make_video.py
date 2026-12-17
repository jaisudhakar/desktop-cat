"""Render the Desktop Cat promo video (1080x1350, 4:5, for LinkedIn and Instagram).

Every cat, toy and effect on screen comes from the app's own code: each scene
runs the real cat simulation (desktop_cat.playground in headless mode) and
paints it onto a mock desktop, with captions and a pointer drawn on top.

    pip install PySide6 numpy        # ffmpeg must be on PATH
    python promo/make_video.py       # -> promo/desktop-cat-promo.mp4
    python promo/make_video.py --stills   # a few PNG frames instead, for checking
"""
from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

from desktop_cat.cat import Cat  # noqa: E402
from desktop_cat.palettes import PALETTES  # noqa: E402
from desktop_cat.playground import Playground  # noqa: E402
from desktop_cat.render import draw_laser, heart_path, make_icon_image  # noqa: E402
from desktop_cat.settings import Settings  # noqa: E402
from desktop_cat.toys import YarnBall  # noqa: E402

W, H, FPS = 1080, 1350, 30
S = 2.8  # cat size on the mock screen

# mock monitor
SCREEN = QRectF(68, 400, 944, 730)  # inner screen
TASKBAR_H = 62
FLOOR = SCREEN.bottom() - TASKBAR_H
AREA = QRect(int(SCREEN.left()), int(SCREEN.top()), int(SCREEN.width()), int(FLOOR - SCREEN.top()))
CAPTION_Y = 150  # baseline area of the headline
FOOTER_Y = 1258
TEXT = 1.0  # caption size multiplier

# Layouts.  9:16 keeps text and logo inside the Reels/Stories safe zone
# (roughly y 250-1500): the top bar and the bottom caption/buttons cover the rest.
FORMATS = {
    "4x5": dict(W=1080, H=1350, SCREEN=(68, 400, 944, 730), CAPTION_Y=150, FOOTER_Y=1258, TEXT=1.0),
    "9x16": dict(W=1080, H=1920, SCREEN=(68, 760, 944, 750), CAPTION_Y=520, FOOTER_Y=286, TEXT=1.14),
}


def configure(fmt: str):
    global W, H, SCREEN, FLOOR, AREA, CAPTION_Y, FOOTER_Y, TEXT
    cfg = FORMATS[fmt]
    W, H = cfg["W"], cfg["H"]
    SCREEN = QRectF(*cfg["SCREEN"])
    FLOOR = SCREEN.bottom() - TASKBAR_H
    AREA = QRect(int(SCREEN.left()), int(SCREEN.top()), int(SCREEN.width()), int(FLOOR - SCREEN.top()))
    CAPTION_Y = cfg["CAPTION_Y"]
    FOOTER_Y = cfg["FOOTER_Y"]
    TEXT = cfg["TEXT"]

INK = QColor("#1d2033")
MUTED = QColor("#5a5f78")
ACCENT = QColor("#f28c28")
REPO = "github.com/jaisudhakar/desktop-cat"

events: list[tuple[float, str]] = []  # (time, sound) for the soundtrack


# ----------------------------------------------------------------------------- easing / helpers


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


def lerp(a, b, t):
    return a + (b - a) * t


def font(family="Inter", px=40, weight=QFont.Weight.Normal):
    f = QFont(family)
    f.setPixelSize(int(px))
    f.setWeight(weight)
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return f


# ----------------------------------------------------------------------------- backdrop


def draw_background(p: QPainter, t: float):
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor("#fff6ea"))
    g.setColorAt(0.55, QColor("#fde9e7"))
    g.setColorAt(1, QColor("#efe4fb"))
    p.fillRect(QRectF(0, 0, W, H), g)
    # soft glows
    for cx, cy, r, col in ((150, 180, 420, "#ffd8a8"), (980, 300, 380, "#ffc9de"), (900, 1250, 460, "#d9ccff")):
        cy *= H / 1350
        rg = QRadialGradient(QPointF(cx, cy), r)
        c = QColor(col)
        c.setAlpha(150)
        rg.setColorAt(0, c)
        c2 = QColor(col)
        c2.setAlpha(0)
        rg.setColorAt(1, c2)
        p.fillRect(QRectF(0, 0, W, H), rg)
    # drifting paw prints
    rnd = random.Random(7)
    for i in range(14):
        x = rnd.uniform(0, W)
        y = (rnd.uniform(0, H) - t * rnd.uniform(8, 18)) % (H + 80) - 40
        draw_paw(p, x, y, rnd.uniform(16, 30), rnd.uniform(-40, 40), 22)


def draw_paw(p: QPainter, x, y, size, angle, alpha):
    p.save()
    p.translate(x, y)
    p.rotate(angle)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(120, 80, 140, alpha))
    p.drawEllipse(QPointF(0, size * 0.25), size * 0.42, size * 0.34)
    for dx, dy in ((-0.42, -0.2), (-0.15, -0.45), (0.15, -0.45), (0.42, -0.2)):
        p.drawEllipse(QPointF(dx * size, dy * size), size * 0.14, size * 0.17)
    p.restore()


def draw_monitor(p: QPainter):
    bezel = SCREEN.adjusted(-18, -18, 18, 18)
    # stand
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#c9c3d6"))
    neck = QPainterPath()
    neck.moveTo(W / 2 - 60, bezel.bottom() - 4)
    neck.lineTo(W / 2 + 60, bezel.bottom() - 4)
    neck.lineTo(W / 2 + 80, bezel.bottom() + 70)
    neck.lineTo(W / 2 - 80, bezel.bottom() + 70)
    neck.closeSubpath()
    p.drawPath(neck)
    p.setBrush(QColor("#b7b0c8"))
    p.drawRoundedRect(QRectF(W / 2 - 170, bezel.bottom() + 62, 340, 18), 9, 9)
    # shadow
    for i in range(14):
        c = QColor(60, 30, 90, 7)
        p.setBrush(c)
        p.drawRoundedRect(bezel.adjusted(-i * 1.5, -i + 14, i * 1.5, i * 1.6 + 14), 40 + i, 40 + i)
    p.setBrush(QColor("#22212b"))
    p.drawRoundedRect(bezel, 36, 36)
    p.setBrush(QColor("#2e2d39"))
    p.drawRoundedRect(bezel.adjusted(3, 3, -3, -3), 33, 33)


def draw_wallpaper(p: QPainter, t: float):
    r = SCREEN
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#7ec8f5"))
    g.setColorAt(0.65, QColor("#b8b5f2"))
    g.setColorAt(1, QColor("#f3c4dc"))
    p.fillRect(r, g)
    # hills
    p.setPen(Qt.PenStyle.NoPen)
    for i, (col, base, amp) in enumerate((("#a4a0e6", 0.62, 40), ("#9088d8", 0.72, 34))):
        path = QPainterPath(QPointF(r.left(), r.bottom()))
        for k in range(0, 41):
            x = r.left() + r.width() * k / 40
            y = r.top() + r.height() * base + math.sin(k / 40 * math.pi * 2.2 + i * 1.7) * amp
            path.lineTo(QPointF(x, y))
        path.lineTo(QPointF(r.right(), r.bottom()))
        path.closeSubpath()
        c = QColor(col)
        c.setAlpha(150)
        p.setBrush(c)
        p.drawPath(path)
    # sun
    p.setBrush(QColor(255, 246, 214, 200))
    p.drawEllipse(QPointF(r.right() - 120, r.top() + 110), 46, 46)


def draw_window(p: QPainter, rect: QRectF, title: str, kind: str):
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(10):
        p.setBrush(QColor(20, 10, 60, 8))
        p.drawRoundedRect(rect.adjusted(-i, -i + 8, i, i + 8), 14 + i, 14 + i)
    p.setBrush(QColor("#fbfbfe"))
    p.drawRoundedRect(rect, 14, 14)
    bar = QRectF(rect.left(), rect.top(), rect.width(), 38)
    p.setBrush(QColor("#ecebf5"))
    path = QPainterPath()
    path.addRoundedRect(bar, 14, 14)
    path.addRect(QRectF(bar.left(), bar.top() + 20, bar.width(), 18))
    p.drawPath(path.simplified())
    for i, col in enumerate(("#ff6b6b", "#ffc145", "#4cd07d")):
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(rect.left() + 22 + i * 20, rect.top() + 19), 6, 6)
    p.setPen(QColor("#6b6f86"))
    p.setFont(font("Inter", 15, QFont.Weight.Medium))
    p.drawText(bar, Qt.AlignmentFlag.AlignCenter, title)
    body = rect.adjusted(20, 54, -20, -18)
    p.setPen(Qt.PenStyle.NoPen)
    if kind == "code":
        rnd = random.Random(3)
        cols = ["#7c6ff0", "#f28c28", "#3fb68b", "#e05a8a", "#9aa0b8"]
        y = body.top()
        while y < body.bottom() - 12:
            x = body.left() + rnd.choice((0, 0, 24, 48))
            for _ in range(rnd.randint(1, 4)):
                w = rnd.uniform(30, 110)
                if x + w > body.right():
                    break
                p.setBrush(QColor(rnd.choice(cols)))
                p.drawRoundedRect(QRectF(x, y, w, 10), 5, 5)
                x += w + 10
            y += 24
    else:
        p.setPen(QColor("#3b3f55"))
        p.setFont(font("Inter", 17, QFont.Weight.Bold))
        p.drawText(QRectF(body.left(), body.top(), body.width(), 24), Qt.AlignmentFlag.AlignLeft, "Q4 report")
        p.setPen(Qt.PenStyle.NoPen)
        bars = (0.45, 0.62, 0.38, 0.8, 0.7, 0.92)
        bw = body.width() / len(bars)
        for i, v in enumerate(bars):
            hgt = (body.height() - 40) * v
            p.setBrush(QColor("#7c6ff0" if i % 2 else "#a99ff7"))
            p.drawRoundedRect(QRectF(body.left() + i * bw + 8, body.bottom() - hgt, bw - 16, hgt), 6, 6)
    p.restore()


def draw_taskbar(p: QPainter):
    r = QRectF(SCREEN.left(), FLOOR, SCREEN.width(), TASKBAR_H)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(28, 26, 44, 225))
    p.drawRect(r)
    cols = ("#5b8def", "#f0a030", "#57b86a", "#e0567a", "#9a6ee0")
    n = len(cols) + 1
    x0 = r.center().x() - n * 54 / 2
    for i in range(n):
        box = QRectF(x0 + i * 54 + 7, r.top() + 11, 40, 40)
        if i == 2:  # our app
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawRoundedRect(box, 10, 10)
            p.drawImage(box.adjusted(3, 3, -3, -3), ICON)
            p.setBrush(QColor("#f28c28"))
            p.drawRoundedRect(QRectF(box.center().x() - 7, r.bottom() - 7, 14, 4), 2, 2)
            continue
        c = cols[i if i < 2 else i - 1]
        p.setBrush(QColor(c))
        p.drawRoundedRect(box.adjusted(4, 4, -4, -4), 9, 9)
    p.setPen(QColor("#e9e7f5"))
    p.setFont(font("Inter", 17, QFont.Weight.Medium))
    p.drawText(r.adjusted(0, 0, -24, 0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "9:41")


def draw_cursor(p: QPainter, x: float, y: float, pressed: bool = False, grab: bool = False):
    p.save()
    p.translate(x, y)
    sc = 1.7 * (0.9 if pressed else 1.0)
    p.scale(sc, sc)
    if grab:
        # a little closed hand
        p.setPen(QPen(QColor("#111"), 1.6))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(-9, -6, 18, 16), 6, 6)
        for i in range(4):
            p.drawEllipse(QRectF(-9 + i * 4.6, -10, 5, 7))
    else:
        path = QPainterPath(QPointF(0, 0))
        for px, py in ((0, 22), (5.5, 17), (9.5, 26), (13, 24.5), (9, 16), (16, 16)):
            path.lineTo(QPointF(px, py))
        path.closeSubpath()
        p.setPen(QPen(QColor("#111"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#ffffff"))
        p.drawPath(path)
    p.restore()


def draw_click_ring(p: QPainter, x, y, age):
    if not 0 <= age <= 0.45:
        return
    k = age / 0.45
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(242, 140, 40, int(220 * (1 - k))), 4))
    p.drawEllipse(QPointF(x, y), 12 + 40 * k, 12 + 40 * k)


# ----------------------------------------------------------------------------- captions


def draw_rich_line(p: QPainter, text: str, cx: float, y: float, f: QFont, base: QColor, accent: QColor):
    """Draw one centred line; words wrapped in *stars* get the accent colour with a marker swash."""
    parts = []
    for i, chunk in enumerate(text.split("*")):
        if chunk:
            parts.append((chunk, i % 2 == 1))
    fm = QFontMetricsF(f)
    total = sum(fm.horizontalAdvance(c) for c, _ in parts)
    x = cx - total / 2
    p.setFont(f)
    for chunk, hi in parts:
        w = fm.horizontalAdvance(chunk)
        if hi:
            sw = QColor(accent)
            sw.setAlpha(70)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(sw)
            p.drawRoundedRect(QRectF(x - 6, y - fm.ascent() * 0.42, w + 12, fm.ascent() * 0.5), 10, 10)
        p.setPen(accent if hi else base)
        p.drawText(QPointF(x, y), chunk)
        x += w


@dataclass
class Caption:
    title: list
    sub: str = ""
    tag: str = ""


def draw_caption(p: QPainter, cap: Caption, local: float, length: float):
    appear = ease_out(local / 0.45)
    leave = 1.0 - ease_in_out((local - (length - 0.3)) / 0.3)
    k = min(appear, leave)
    if k <= 0:
        return
    p.save()
    p.setOpacity(k)
    dy = (1 - appear) * 40 + (1 - leave) * -20
    y = CAPTION_Y + dy
    if cap.tag:
        f = font("Inter", 24, QFont.Weight.Bold)
        fm = QFontMetricsF(f)
        w = fm.horizontalAdvance(cap.tag) + 40
        pill = QRectF(W / 2 - w / 2, y - 100, w, 44)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(INK)
        p.drawRoundedRect(pill, 22, 22)
        p.setPen(QColor("#ffffff"))
        p.setFont(f)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, cap.tag)
    f = font("Inter Display", (80 if len(cap.title) == 1 else 70) * TEXT, QFont.Weight.ExtraBold)
    f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 98)
    line_h = 84 * TEXT if len(cap.title) > 1 else 0
    if len(cap.title) > 1:
        y -= 32 * TEXT
    for i, line in enumerate(cap.title):
        draw_rich_line(p, line, W / 2, y + 30 + i * line_h, f, INK, ACCENT)
    if cap.sub:
        sf = font("Inter", 34 * TEXT, QFont.Weight.Medium)
        p.setFont(sf)
        p.setPen(MUTED)
        sy = y + 30 + (len(cap.title) - 1) * line_h + 62 * TEXT
        p.drawText(QRectF(40, sy - 40, W - 80, 54), Qt.AlignmentFlag.AlignCenter, cap.sub)
    p.restore()


def draw_footer(p: QPainter, alpha: float = 1.0):
    p.save()
    p.setOpacity(alpha)
    f = font("Inter", 26, QFont.Weight.Bold)
    fm = QFontMetricsF(f)
    label = "Desktop Cat"
    sub = "  ·  free for Windows & Ubuntu"
    fs = font("Inter", 26, QFont.Weight.Medium)
    w = 44 + 12 + fm.horizontalAdvance(label) + QFontMetricsF(fs).horizontalAdvance(sub)
    x = W / 2 - w / 2
    y = FOOTER_Y
    p.drawImage(QRectF(x, y - 8, 44, 44), ICON)
    p.setFont(f)
    p.setPen(INK)
    p.drawText(QPointF(x + 56, y + 23), label)
    p.setFont(fs)
    p.setPen(MUTED)
    p.drawText(QPointF(x + 56 + fm.horizontalAdvance(label), y + 23), sub)
    p.restore()


# ----------------------------------------------------------------------------- scenes


def new_world(seed: int) -> Playground:
    random.seed(seed)
    pg = Playground(Settings(path=os.devnull, scale=S), headless=True)
    pg.set_areas([AREA])
    pg.request_save = lambda: None
    return pg


def spawn(pg, coat, x, y=None, facing=1, state=None, dur=99.0, energy=1.0):
    cat = Cat(pg, coat, coat.title(), x=x, y=y)
    cat.facing = facing
    cat.energy = energy
    if state:
        cat.set_state(state, dur)
    pg.cats.append(cat)
    return cat


def paint_entity(p: QPainter, e):
    x, y, w, h = e.window_rect()
    p.save()
    p.translate(x, y)
    e.paint(p)
    p.restore()


@dataclass
class Scene:
    length: float
    caption: Caption
    seed: int = 1
    pointer: dict = field(default_factory=dict)  # filled by script: x, y, pressed, grab, clicks

    def setup(self, pg):  # override
        pass

    def script(self, pg, t, dt):  # override; called before each sim step
        pass

    def overlay(self, p, pg, t):  # override; drawn above the cats
        pass


class Hook(Scene):
    def setup(self, pg):
        self.cat = None

    def script(self, pg, t, dt):
        if self.cat is None and t >= 0.9:
            self.cat = spawn(pg, "orange", SCREEN.center().x(), SCREEN.top() + 60, facing=-1)
            self.cat.set_state("air")
        c = self.cat
        if c is not None and c.on_ground and c.state not in ("sit", "land") and t > 1.6:
            c.set_state("sit", 99)
        if c is not None and t >= 2.15 and not getattr(self, "said", False):
            self.said = True
            c.say("Meow!", 1.6)
            events.append((self.t0 + t, "meow"))


class Meet(Scene):
    def setup(self, pg):
        cx = SCREEN.center().x()
        a = spawn(pg, "orange", SCREEN.left() + 110, facing=1, state="walk", dur=99)
        a.target_x = cx - 120
        b = spawn(pg, "calico", SCREEN.right() - 110, facing=-1, state="walk", dur=99)
        b.target_x = cx + 120
        self.cats = (a, b)

    def script(self, pg, t, dt):
        for c in self.cats:
            if c.state != "walk" and c.state not in ("sit",):
                c.set_state("sit", 99)
                c.facing = 1 if c is self.cats[0] else -1
                c.look_x = 1.0
                c.happy = 1.5
                c.emit("heart", 1)


class Habits(Scene):
    def setup(self, pg):
        w = SCREEN.width()
        self.g = spawn(pg, "siamese", SCREEN.left() + w * 0.2, facing=1, state="groom")
        self.z = spawn(pg, "grey", SCREEN.left() + w * 0.5, facing=1, state="sleep", energy=0.2)
        self.z.z_in = 0.2
        self.s = spawn(pg, "tuxedo", SCREEN.left() + w * 0.8, facing=-1, state="stretch", dur=2.2)

    def script(self, pg, t, dt):
        self.z.energy = 0.2
        if self.s.state not in ("stretch", "sit"):
            self.s.set_state("sit", 99)
        if t > 2.6 and self.s.state == "sit" and not getattr(self, "again", False):
            self.again = True
            self.s.set_state("stretch", 3)


class Pet(Scene):
    CLICKS = (1.05, 1.65, 2.25)

    def setup(self, pg):
        self.cat = spawn(pg, "orange", SCREEN.center().x() - 40, facing=1, state="sit")
        self.done = set()

    def script(self, pg, t, dt):
        hx = self.cat.x - 8 * S
        hy = self.cat.y - 30 * S
        start = (SCREEN.right() - 140, SCREEN.top() + 150)
        k = ease_in_out(t / 0.95)
        x, y = lerp(start[0], hx, k), lerp(start[1], hy, k)
        for i, ct in enumerate(self.CLICKS):
            if t >= ct and i not in self.done:
                self.done.add(i)
                self.cat.pet()
                if i == 0:
                    self.cat.say("Purr~", 2.2)
                events.append((self.t0 + t, "click"))
        pressed = any(0 <= t - ct < 0.12 for ct in self.CLICKS)
        if t > 2.6:
            x, y = lerp(hx, hx + 160, ease_in_out((t - 2.6) / 0.6)), lerp(hy, hy - 60, ease_in_out((t - 2.6) / 0.6))
        self.pointer = {"x": x, "y": y, "pressed": pressed, "clicks": [(hx, hy, t - ct) for ct in self.CLICKS]}


class Yarn(Scene):
    def setup(self, pg):
        w = SCREEN.width()
        self.a = spawn(pg, "orange", SCREEN.left() + w * 0.68, facing=-1, state="stand", dur=99)
        self.b = spawn(pg, "black", SCREEN.left() + w * 0.88, facing=-1, state="sit", dur=99)
        self.ball = YarnBall(pg, SCREEN.left() + 150, SCREEN.top() + 170, 0, 0, color="#e0567a")
        self.ball.held = True
        pg.toys.append(self.ball)

    def script(self, pg, t, dt):
        path_t = ease_in_out(t / 0.55)
        if t < 0.55:
            self.ball.x = lerp(SCREEN.left() + 150, SCREEN.left() + 330, path_t)
            self.ball.y = lerp(SCREEN.top() + 200, SCREEN.top() + 150, path_t)
            self.pointer = {"x": self.ball.x + 8, "y": self.ball.y + 4, "grab": True}
        elif self.ball.held:
            self.ball.held = False
            self.ball.kick(900, -350)
            events.append((self.t0 + t, "whoosh"))
        else:
            k = ease_in_out((t - 0.55) / 0.5)
            self.pointer = {"x": SCREEN.left() + 338 + 40 * k, "y": SCREEN.top() + 154 - 30 * k, "alpha": 1 - k}


class Laser(Scene):
    def setup(self, pg):
        w = SCREEN.width()
        spawn(pg, "orange", SCREEN.left() + w * 0.25, facing=1, state="stand", dur=99)
        spawn(pg, "siamese", SCREEN.left() + w * 0.55, facing=-1, state="sit", dur=99)
        spawn(pg, "calico", SCREEN.left() + w * 0.8, facing=-1, state="stand", dur=99)
        self.dot = (0.0, 0.0)
        pg.laser_point = lambda: self.dot

    def script(self, pg, t, dt):
        cx = SCREEN.center().x()
        x = cx + SCREEN.width() * 0.38 * math.sin(t * 1.35 + 0.6)
        hop = max(0.0, math.sin(t * 2.4 - 1.0)) ** 4
        y = FLOOR - 16 - 230 * hop
        self.dot = (x, y)

    def overlay(self, p, pg, t):
        x, y = self.dot
        p.save()
        p.translate(x, y)
        p.scale(2.0, 2.0)
        draw_laser(p, 6.5, (math.sin(t * 12) + 1) / 2)
        p.restore()
        draw_cursor(p, x - 12, y - 14)


class Toss(Scene):
    def setup(self, pg):
        self.cat = spawn(pg, "tuxedo", SCREEN.left() + 260, facing=1, state="stand", dur=99)
        self.released = False
        self.landed_said = False

    def script(self, pg, t, dt):
        c = self.cat
        grab_x, grab_y = c.x + 2, c.y - 78 * S
        if t < 0.55:
            k = ease_in_out(t / 0.55)
            self.pointer = {"x": lerp(SCREEN.right() - 200, grab_x, k), "y": lerp(SCREEN.top() + 120, grab_y, k)}
            self.start = (grab_x, grab_y)
        elif t < 1.75:
            k = ease_in_out((t - 0.55) / 1.2)
            sx, sy = self.start
            x = lerp(sx, sx + 230, k)
            y = lerp(sy, SCREEN.top() + 150, k) + math.sin(k * math.pi) * -40
            if not c.held:
                events.append((self.t0 + t, "click"))
            c.grab(x, y)
            self.pointer = {"x": x, "y": y, "grab": True}
        else:
            if not self.released:
                self.released = True
                c.throw(1450, -950)
                c.say("Wheee!", 1.4)
                events.append((self.t0 + t, "whoosh"))
            k = ease_out((t - 1.75) / 0.6)
            self.pointer = {"x": self.start[0] + 230 + 60 * k, "y": SCREEN.top() + 150 - 20 * k, "alpha": 1 - k}
            if c.on_ground and not self.landed_said:
                self.landed_said = True
                events.append((self.t0 + t, "thud"))
                c.set_state("sit", 99)
                c.say("Again!", 1.6)


class Feed(Scene):
    def setup(self, pg):
        self.cat = spawn(pg, "calico", SCREEN.left() + 280, facing=1, state="sleep", energy=0.4)
        self.cat.z_in = 0.3
        self.dropped = False

    def script(self, pg, t, dt):
        if not self.dropped and t > 0.35:
            self.dropped = True
            pg.drop_fish(near=self.cat)
            fish = pg.foods[-1]
            fish.x = self.cat.x + 330
            fish.vx = 0
            events.append((self.t0 + t, "pop"))


class Outro(Scene):
    def setup(self, pg):
        keys = list(PALETTES)
        n = len(keys)
        for i, key in enumerate(keys):
            x = SCREEN.left() + SCREEN.width() * (i + 0.5) / n
            c = spawn(pg, key, x, facing=1 if i < n / 2 else -1, state="sit", dur=99)
            c.look_x = 0.3
        self.next_heart = 0.4

    def script(self, pg, t, dt):
        if t >= self.next_heart:
            self.next_heart += 0.55
            c = random.choice(pg.cats)
            c.happy = 1.2
            c.emit("heart", 1)

    def overlay(self, p, pg, t):
        k = ease_out((t - 0.5) / 0.6)
        if k <= 0:
            return
        p.save()
        p.setOpacity(k)
        f = font("Inter", 30, QFont.Weight.Bold)
        fm = QFontMetricsF(f)
        w = fm.horizontalAdvance(REPO) + 64
        pill = QRectF(W / 2 - w / 2, SCREEN.top() + 70 + (1 - k) * 20, w, 64)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(8):
            p.setBrush(QColor(30, 10, 60, 10))
            p.drawRoundedRect(pill.adjusted(-i, -i + 6, i, i + 6), 32 + i, 32 + i)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(pill, 32, 32)
        p.setPen(INK)
        p.setFont(f)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, REPO)
        p.restore()


SCENES: list[Scene] = [
    Hook(3.4, Caption(["Your desktop is", "*too serious.*"]), seed=3),
    Meet(4.0, Caption(["Meet *Desktop Cat*"], "A tiny cat that lives on your taskbar", tag="NEW  ·  FREE & OPEN SOURCE"), seed=5),
    Habits(4.0, Caption(["It naps, grooms", "& *stretches*"]), seed=2),
    Pet(3.4, Caption(["Click to *pet*"], "Purrs, hearts and happy eyes"), seed=4),
    Yarn(4.8, Caption(["Toss a *yarn ball*"], "It chases, bats and pounces"), seed=11),
    Laser(4.4, Caption(["*Laser* pointer mode"], "Wave your mouse. Watch the chaos."), seed=8),
    Toss(3.6, Caption(["Pick it up. *Throw it.*"], "It always lands on its feet"), seed=6),
    Feed(3.8, Caption(["Drop a *fish*"], "Snack time wakes everyone up"), seed=9),
    Outro(4.6, Caption(["*Desktop Cat*"], "Free for Windows & Ubuntu", tag="ADOPT ONE TODAY"), seed=12),
]


# ----------------------------------------------------------------------------- frame loop


def render(out_mp4: Path | None, stills: list[float] | None):
    global ICON
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    QGuiApplication.setFont(font("Inter", 12, QFont.Weight.DemiBold))
    ICON = make_icon_image(128)

    # static layers
    static = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(static)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_monitor(p)
    p.end()
    desk = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    desk.fill(Qt.GlobalColor.transparent)
    p = QPainter(desk)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    draw_wallpaper(p, 0)
    draw_window(p, QRectF(SCREEN.left() + 46, SCREEN.top() + 46, 520, 330), "main.py", "code")
    draw_window(p, QRectF(SCREEN.left() + 470, SCREEN.top() + 130, 420, 300), "Dashboard", "chart")
    draw_taskbar(p)
    p.end()

    total = sum(s.length for s in SCENES)
    nframes = int(round(total * FPS))
    proc = None
    if out_mp4 is not None:
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-movflags", "+faststart", str(out_mp4),
        ]  # fmt: skip
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    frame = QImage(W, H, QImage.Format.Format_ARGB32)
    dt = 1.0 / FPS
    t0 = 0.0
    fi = 0
    for scene in SCENES:
        scene.t0 = t0
        pg = new_world(scene.seed)
        scene.setup(pg)
        n = int(round(scene.length * FPS))
        for k in range(n):
            t = k * dt
            gt = t0 + t
            scene.pointer = {}
            scene.script(pg, t, dt)
            pg.step(dt)
            want = stills is None or any(abs(gt - s) < dt / 2 for s in stills)
            if want:
                p = QPainter(frame)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                draw_background(p, gt)
                draw_caption(p, scene.caption, t, scene.length)
                p.drawImage(0, 0, static)
                p.drawImage(0, 0, desk)
                # cats & toys live inside the screen
                p.save()
                clip = QPainterPath()
                clip.addRoundedRect(SCREEN, 18, 18)
                p.setClipPath(clip)
                fade = min(ease_out(t / 0.25), 1 - ease_in_out((t - (scene.length - 0.2)) / 0.2))
                p.setOpacity(fade)
                for e in list(pg.toys) + list(pg.foods) + list(pg.cats):
                    paint_entity(p, e)
                p.setOpacity(1.0)
                scene.overlay(p, pg, t)
                ptr = scene.pointer
                for cx, cy, age in ptr.get("clicks", []):
                    draw_click_ring(p, cx, cy, age)
                if "x" in ptr:
                    p.setOpacity(ptr.get("alpha", 1.0))
                    draw_cursor(p, ptr["x"], ptr["y"], ptr.get("pressed", False), ptr.get("grab", False))
                    p.setOpacity(1.0)
                p.restore()
                draw_footer(p, 1.0 if not isinstance(scene, Outro) else 1.0)
                # gentle fade in/out of the whole video
                edge = min(gt / 0.35, (total - gt) / 0.5)
                if edge < 1:
                    p.fillRect(QRectF(0, 0, W, H), QColor(255, 246, 234, int(255 * (1 - clamp(edge)))))
                p.end()
                if proc is not None:
                    proc.stdin.write(frame.constBits().tobytes())
                else:
                    name = ROOT / "promo" / f"still_{gt:05.2f}.png"
                    frame.save(str(name))
                    print("wrote", name)
            fi += 1
        t0 += scene.length
    if proc is not None:
        proc.stdin.close()
        proc.wait()
    return total


# ----------------------------------------------------------------------------- soundtrack


def make_soundtrack(path: Path, length: float, sr: int = 44100):
    """A light ukulele-style loop (Karplus-Strong plucks) with a bell melody and small sound effects."""
    import numpy as np

    rng = np.random.default_rng(1)
    n = int(length * sr)
    out = np.zeros(n + sr * 2)

    def pluck(freq, dur=1.6, amp=0.18, bright=0.5):
        period = int(sr / freq)
        buf = rng.uniform(-1, 1, period) * amp
        samples = np.zeros(int(dur * sr))
        decay = 0.996
        for i in range(len(samples)):
            v = buf[i % period]
            samples[i] = v
            buf[i % period] = decay * (bright * v + (1 - bright) * buf[(i + 1) % period])
        return samples

    def bell(freq, dur=1.2, amp=0.09):
        tt = np.arange(int(dur * sr)) / sr
        env = np.exp(-tt * 4.0)
        return amp * env * (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * freq * 2.76 * tt) * np.exp(-tt * 6))

    def add(sig, at):
        i = int(at * sr)
        j = min(len(out), i + len(sig))
        if i < len(out):
            out[i:j] += sig[: j - i]

    note = lambda m: 440.0 * 2 ** ((m - 69) / 12)  # noqa: E731
    # C  G  Am  F   (ukulele voicings, MIDI)
    chords = [(60, 64, 67, 72), (59, 62, 67, 71), (57, 64, 69, 72), (57, 65, 69, 72)]
    bpm = 104
    beat = 60 / bpm
    cache: dict = {}

    def strum(midis, at, amp):
        for i, m in enumerate(midis):
            key = (m, round(amp, 3))
            if key not in cache:
                cache[key] = pluck(note(m), 1.4, amp)
            add(cache[key], at + i * 0.012)

    t = 0.0
    bar = 0
    pattern = (0, 1, 1.5, 2.5, 3, 3.5)  # strum positions within a bar (beats)
    melody = [72, 76, 79, 76, 74, 79, 83, 79, 72, 76, 81, 76, 77, 81, 84, 81]
    while t < length + beat * 4:
        ch = chords[bar % 4]
        for j, pos in enumerate(pattern):
            strum(ch, t + pos * beat, 0.16 if pos in (0, 2.5) else 0.1)
        # bass
        add(pluck(note(ch[0] - 12), 1.8, 0.22, bright=0.35), t)
        add(pluck(note(ch[0] - 12), 1.8, 0.16, bright=0.35), t + 2 * beat)
        # bells every other bar pair
        if bar >= 1:
            for k in range(4):
                m = melody[(bar % 4) * 4 + k]
                add(bell(note(m)), t + k * beat)
        t += 4 * beat
        bar += 1

    def blip(f0, f1, dur, amp):
        tt = np.arange(int(dur * sr)) / sr
        f = np.linspace(f0, f1, len(tt))
        return amp * np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-tt * 12)

    def noise_whoosh(dur=0.35, amp=0.12):
        m = int(dur * sr)
        x = rng.standard_normal(m)
        x = np.convolve(x, np.ones(30) / 30, mode="same")
        env = np.sin(np.linspace(0, np.pi, m)) ** 2
        return amp * 6 * x * env

    sfx = {
        "click": blip(1400, 900, 0.08, 0.25),
        "pop": blip(500, 1300, 0.12, 0.25),
        "meow": blip(700, 1100, 0.25, 0.12) + blip(1100, 650, 0.25, 0.08),
        "whoosh": noise_whoosh(),
        "thud": blip(160, 60, 0.18, 0.4),
    }
    for at, kind in events:
        add(sfx[kind], at)

    out = out[:n]
    # fade in/out, normalise
    fade_in = int(0.4 * sr)
    fade_out = int(1.6 * sr)
    out[:fade_in] *= np.linspace(0, 1, fade_in)
    out[-fade_out:] *= np.linspace(1, 0, fade_out)
    out = out / (np.abs(out).max() + 1e-9) * 0.7
    data = (out * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", nargs="*", type=float, help="render PNG stills at these times instead of a video")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--format", choices=sorted(FORMATS), default="4x5",
                    help="4x5 = 1080x1350 feed video (default), 9x16 = 1080x1920 Reels/Stories/Shorts")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()
    configure(args.format)
    if not args.output:
        suffix = "" if args.format == "4x5" else "-" + args.format
        args.output = str(ROOT / "promo" / f"desktop-cat-promo{suffix}.mp4")
    if args.stills is not None:
        render(None, args.stills or [1.0, 5.0, 9.0, 13.0, 16.5, 21.0, 26.0, 29.5, 33.5])
        return
    out = Path(args.output)
    silent = out.with_name(out.stem + "-silent.mp4")
    total = render(silent, None)
    if args.no_music:
        silent.replace(out)
        print("wrote", out)
        return
    wav = out.with_suffix(".wav")
    make_soundtrack(wav, total)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
        check=True,
    )  # fmt: skip
    silent.unlink()
    wav.unlink()
    print("wrote", out)


if __name__ == "__main__":
    main()
