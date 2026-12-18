"""Vector drawing of the cat, its toys and little effects.

Everything is drawn in "units" with the origin at the point on the ground
directly below the cat (y grows downwards, so the cat lives at negative y).
The cat is always drawn facing right; the caller mirrors the painter for a
left-facing cat.  The caller also applies the size scale.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QTransform,
)

from .palettes import Palette

OUTLINE_W = 1.6


@dataclass
class Pose:
    kind: str = "stand"  # stand walk run sit groom lie sleep stretch crouch air held eat bat
    phase: float = 0.0  # leg cycle (radians)
    tail: float = 0.0  # tail sway, -1..1
    t: float = 0.0  # free running time, for breathing etc.
    eyes: str = "open"  # open wide closed happy annoyed
    look_x: float = 0.0  # pupil direction, -1..1
    look_y: float = 0.0
    angle: float = 0.0  # body tilt while airborne (deg, negative = nose up)
    ears_back: bool = False
    mouth: str = ""  # "", "open", "tongue"
    blush: bool = False
    wiggle: float = 0.0  # butt wiggle before a pounce
    swipe: float = 0.0  # 0..1 progress of a paw swipe


# --------------------------------------------------------------------------- helpers


def _pen(color: QColor, width: float) -> QPen:
    return QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _pts(*pts) -> list[QPointF]:
    return [QPointF(x, y) for x, y in pts]


def _line_path(*pts) -> QPainterPath:
    path = QPainterPath(QPointF(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(QPointF(*pt))
    return path


def _curve(start, c1, c2, end) -> QPainterPath:
    path = QPainterPath(QPointF(*start))
    path.cubicTo(QPointF(*c1), QPointF(*c2), QPointF(*end))
    return path


def _ellipse(cx, cy, rx, ry) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def _stroke_outlined(p: QPainter, path: QPainterPath, width: float, color: QColor, outline: QColor):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(outline, width + OUTLINE_W * 1.6))
    p.drawPath(path)
    p.setPen(_pen(color, width))
    p.drawPath(path)


def _sub_path(path: QPainterPath, start: float, end: float, steps: int = 10) -> QPainterPath:
    pts = [path.pointAtPercent(start + (end - start) * i / steps) for i in range(steps + 1)]
    sub = QPainterPath(pts[0])
    for pt in pts[1:]:
        sub.lineTo(pt)
    return sub


def _fill_shape(p: QPainter, pal: Palette, path: QPainterPath, fill: QColor, decorate=None):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawPath(path)
    if decorate is not None:
        p.save()
        p.setClipPath(path, Qt.ClipOperation.IntersectClip)
        decorate()
        p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(pal.outline, OUTLINE_W))
    p.drawPath(path)


def _leg(p: QPainter, pal: Palette, top, foot, far: bool, width: float = 6.4):
    if pal.points is not None:
        col = pal.points.darker(118) if far else pal.points
    else:
        col = pal.dark if far else pal.fur
    path = _line_path(top, foot)
    _stroke_outlined(p, path, width, col, pal.outline)
    if pal.socks is not None:
        sock = pal.socks.darker(110) if far else pal.socks
        tx, ty = top
        fx, fy = foot
        k = 0.28
        p.setPen(_pen(sock, width))
        p.drawLine(QPointF(fx + (tx - fx) * k, fy + (ty - fy) * k), QPointF(fx, fy))


def _tail(p: QPainter, pal: Palette, path: QPainterPath, width: float = 6.0):
    col = pal.points or pal.fur
    if pal.tuft is not None:  # lions: thinner tail with a tassel on the end
        _stroke_outlined(p, _sub_path(path, 0.0, 0.9), width * 0.8, col, pal.outline)
        end = path.pointAtPercent(1.0)
        before = path.pointAtPercent(0.9)
        ang = math.degrees(math.atan2(end.y() - before.y(), end.x() - before.x()))
        p.save()
        p.translate(end)
        p.rotate(ang)
        tassel = QPainterPath(QPointF(-6.5, 0))
        tassel.cubicTo(QPointF(-4, -6.5), QPointF(4, -6.5), QPointF(6, -1.5))
        tassel.lineTo(QPointF(3.5, 0))
        tassel.lineTo(QPointF(6, 1.5))
        tassel.cubicTo(QPointF(4, 6.5), QPointF(-4, 6.5), QPointF(-6.5, 0))
        p.setPen(_pen(pal.outline, OUTLINE_W))
        p.setBrush(pal.tuft)
        p.drawPath(tassel)
        p.restore()
        return
    _stroke_outlined(p, path, width, col, pal.outline)
    tip = pal.stripe or pal.socks
    if tip is not None and pal.points is None:
        p.setPen(_pen(tip, width))
        p.drawPath(_sub_path(path, 0.82, 1.0))


def _body(p: QPainter, pal: Palette, cx, cy, rx, ry, rotate: float = 0.0, belly=True, stripes=True):
    path = _ellipse(cx, cy, rx, ry)
    if rotate:
        tr = QTransform().translate(cx, cy).rotate(rotate).translate(-cx, -cy)
        path = tr.map(path)

    def deco():
        if rotate:
            p.translate(cx, cy)
            p.rotate(rotate)
            p.translate(-cx, -cy)
        for col, x, y, w, h in pal.patches:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(QRectF(cx + x, cy + y + 12, w, h))
        if belly:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(pal.belly)
            p.drawEllipse(QPointF(cx + rx * 0.25, cy + ry * 0.95), rx * 0.62, ry * 0.5)
        if stripes and pal.stripe is not None:
            p.setPen(_pen(pal.stripe, 3.4))
            top = cy - ry
            for i, dx in enumerate((-0.55, -0.25, 0.05)):
                x = cx + rx * dx
                path_s = QPainterPath(QPointF(x, top - 2))
                path_s.quadTo(QPointF(x - 1, top + ry * 0.5), QPointF(x - 4, top + ry * 0.85))
                p.drawPath(path_s)
        if pal.points is not None:
            # darker shading towards the rear, like a real point coat
            p.setPen(Qt.PenStyle.NoPen)
            shade = QColor(pal.points)
            shade.setAlpha(55)
            p.setBrush(shade)
            p.drawEllipse(QPointF(cx - rx * 0.8, cy - ry * 0.3), rx * 0.45, ry * 0.9)

    _fill_shape(p, pal, path, pal.fur, deco)
    return path


def _eye(p: QPainter, pal: Palette, x, y, style: str, look_x: float, look_y: float):
    if style in ("closed", "blink"):
        path = QPainterPath(QPointF(x - 3.0, y - 0.2))
        path.quadTo(QPointF(x, y + 2.4), QPointF(x + 3.0, y - 0.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pal.outline, 1.3))
        p.drawPath(path)
        return
    if style == "happy":
        path = QPainterPath(QPointF(x - 3.0, y + 1.2))
        path.quadTo(QPointF(x, y - 2.8), QPointF(x + 3.0, y + 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pal.outline, 1.4))
        p.drawPath(path)
        return
    rx, ry = 3.1, 3.7
    p.setPen(_pen(pal.outline, 0.9))
    p.setBrush(pal.eye)
    p.drawEllipse(QPointF(x, y), rx, ry)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#151018"))
    px, py = x + look_x * 0.9, y + look_y * 0.9
    if style == "wide":
        p.drawEllipse(QPointF(px, py), 2.2, 2.6)
    else:
        p.drawEllipse(QPointF(px, py), 1.0, 2.9)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QPointF(x - 1.1, y - 1.5), 0.95, 0.95)
    if style == "annoyed":
        lid = QPainterPath()
        lid.addRect(QRectF(x - rx - 1, y - ry - 1, rx * 2 + 2, ry * 0.95 + 1))
        p.save()
        p.setClipPath(_ellipse(x, y, rx + 0.5, ry + 0.5))
        p.setBrush(pal.points or pal.fur)
        p.drawPath(lid)
        p.restore()
        p.setPen(_pen(pal.outline, 1.2))
        p.drawLine(QPointF(x - rx, y - ry * 0.05), QPointF(x + rx, y - ry * 0.05))


def _mane_path(radius: float, tufts: int, depth: float, phase: float = 0.0) -> QPainterPath:
    """A shaggy ring: a circle with rounded tufts all around."""
    path = QPainterPath()
    steps = tufts * 8
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps + phase
        wave = abs(math.cos(tufts * (a - phase) / 2))  # rounded bumps, sharp dips between
        r = radius + depth * (wave ** 0.6 - 0.5)
        pt = QPointF(1 + math.cos(a) * r, 2 + math.sin(a) * r * 0.94)
        if i == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    return path


def _draw_mane(p: QPainter, pal: Palette, pose: Pose):
    sway = math.sin(pose.t * 1.6) * 0.04
    outer = _mane_path(22.5, 13, 5.5, sway)
    p.setPen(_pen(pal.outline, OUTLINE_W))
    p.setBrush(pal.mane)
    p.drawPath(outer)
    if pal.mane_inner is not None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.mane_inner)
        p.drawPath(_mane_path(18.0, 11, 4.0, 0.25 - sway))
    # a few strands for texture
    strand = QColor(pal.mane)
    strand.setAlpha(170)
    p.setPen(_pen(strand.darker(125), 1.0))
    for i in range(12):
        a = 2 * math.pi * (i + 0.5) / 12
        r0, r1 = 15.5, 21.0
        p.drawLine(QPointF(1 + math.cos(a) * r0, 2 + math.sin(a) * r0), QPointF(1 + math.cos(a) * r1, 2 + math.sin(a) * r1))


def _round_ears(p: QPainter, pal: Palette, pose: Pose):
    if pose.ears_back:
        spots = ((-14, -7, -30), (18, -7, 30))
    else:
        spots = ((-10.5, -12.5, -20), (13.5, -12.5, 20))
    for x, y, rot in spots:
        p.save()
        p.translate(x, y)
        p.rotate(rot)
        p.setPen(_pen(pal.outline, OUTLINE_W))
        p.setBrush(pal.fur)
        p.drawEllipse(QPointF(0, 0), 5.2, 4.6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.inner_ear)
        p.drawEllipse(QPointF(0, 0.6), 2.8, 2.4)
        p.restore()


def draw_head(p: QPainter, pal: Palette, cx: float, cy: float, pose: Pose, tilt: float = 0.0):
    p.save()
    p.translate(cx, cy)
    p.rotate(tilt)
    ear_col = pal.points or pal.fur

    if pal.mane is not None:
        _draw_mane(p, pal, pose)
    if pal.round_ears:
        _round_ears(p, pal, pose)
        ears = ()
    elif pose.ears_back:
        ears = (_pts((-14, -3), (-21, -12), (-6, -11)), _pts((8, -11), (23, -12), (16, -3)))
    else:
        ears = (_pts((-14, -4), (-11, -20), (-3, -11)), _pts((5, -11), (14, -20), (16, -4)))
    for tri in ears:
        p.setPen(_pen(pal.outline, OUTLINE_W))
        p.setBrush(ear_col)
        p.drawPolygon(QPolygonF(tri))
        cxe = sum(pt.x() for pt in tri) / 3
        cye = sum(pt.y() for pt in tri) / 3 + 1.5
        inner = [QPointF(cxe + (pt.x() - cxe) * 0.5, cye + (pt.y() - cye) * 0.5) for pt in tri]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.inner_ear)
        p.drawPolygon(QPolygonF(inner))

    head = _ellipse(1, 0, 15.5, 13)

    def deco():
        for col, x, y, w, h in pal.head_patches:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(QRectF(x, y, w, h))
        if pal.points is not None:
            mask = QColor(pal.points)
            mask.setAlpha(215)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(mask)
            p.drawEllipse(QPointF(2, 4), 9.5, 8.5)
        if pal.stripe is not None:
            p.setPen(_pen(pal.stripe, 1.8))
            for x0, x1 in ((-2, -1.5), (2, 2), (6, 5.5)):
                p.drawLine(QPointF(x0, -13), QPointF(x1, -8))

    _fill_shape(p, pal, head, pal.fur, deco)

    # muzzle
    if pal.round_ears:  # big-cat muzzle: broader, with a lighter chin
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.belly)
        p.drawEllipse(QPointF(-0.6, 5.8), 4.4, 3.6)
        p.drawEllipse(QPointF(4.6, 5.8), 4.4, 3.6)
        p.drawEllipse(QPointF(2.0, 9.2), 3.4, 2.2)
    elif pal.points is None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.belly)
        p.drawEllipse(QPointF(-0.2, 5.6), 3.6, 3.0)
        p.drawEllipse(QPointF(4.2, 5.6), 3.6, 3.0)

    if pose.blush:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 120, 140, 110))
        p.drawEllipse(QPointF(-8.5, 4.5), 3.0, 1.8)
        p.drawEllipse(QPointF(12.5, 4.5), 3.0, 1.8)

    _eye(p, pal, -3.5, -1.0, pose.eyes, pose.look_x, pose.look_y)
    _eye(p, pal, 7.5, -1.0, pose.eyes, pose.look_x, pose.look_y)

    # nose
    p.setPen(_pen(pal.outline, 0.7))
    p.setBrush(pal.nose)
    p.drawPolygon(QPolygonF(_pts((0.4, 2.6), (3.6, 2.6), (2.0, 4.3))))

    # mouth
    if pose.mouth in ("open", "tongue"):
        p.setPen(_pen(pal.outline, 0.9))
        p.setBrush(QColor("#7a2f3a"))
        p.drawEllipse(QPointF(2.0, 7.6), 2.4, 2.0 if pose.mouth == "open" else 1.6)
        if pose.mouth == "tongue":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#f27d8e"))
            p.drawEllipse(QPointF(2.6, 9.0), 1.8, 1.4)
    else:
        mouth = QPainterPath(QPointF(-0.6, 6.0))
        mouth.quadTo(QPointF(0.7, 7.6), QPointF(2.0, 5.8))
        mouth.quadTo(QPointF(3.3, 7.6), QPointF(4.6, 6.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pal.outline, 0.8))
        p.drawLine(QPointF(2.0, 4.3), QPointF(2.0, 5.8))
        p.drawPath(mouth)

    # whiskers
    wc = QColor(pal.outline)
    wc.setAlpha(150)
    p.setPen(_pen(wc, 0.6))
    for dy in (-2.0, 0.6, 3.2):
        p.drawLine(QPointF(-4.5, 5.2), QPointF(-19.0, 5.2 + dy))
        p.drawLine(QPointF(8.5, 5.2), QPointF(23.0, 5.2 + dy))
    p.restore()


# --------------------------------------------------------------------------- poses


def _shadow(p: QPainter, rx: float = 26.0):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 38))
    p.drawEllipse(QPointF(0, 0), rx, 3.4)


def _draw_standing(p: QPainter, pal: Palette, pose: Pose):
    kind = pose.kind
    run = kind == "run"
    walk = kind in ("walk", "run")
    ph = pose.phase
    stride = 11.0 if run else 6.0
    lift = 6.0 if run else 3.2
    if run:
        bob = math.sin(2 * ph) * 1.8
    elif walk:
        bob = -abs(math.sin(ph)) * 1.2
    else:
        bob = math.sin(pose.t * 2.2) * 0.4

    if run:
        offs = {"fn": 0.0, "ff": 0.5, "bn": math.pi, "bf": math.pi + 0.5}
    else:
        offs = {"fn": 0.0, "ff": math.pi, "bn": math.pi, "bf": 0.0}

    def foot(hx, key):
        if not walk:
            return (hx, 0.0)
        a = ph + offs[key]
        return (hx + math.sin(a) * stride, -max(0.0, math.cos(a)) * lift)

    _shadow(p, 30 if run else 27)
    hip_y = -24 + bob
    # far legs
    _leg(p, pal, (-13, hip_y), foot(-13, "bf"), far=True)
    _leg(p, pal, (18, hip_y), foot(18, "ff"), far=True)
    # near legs
    _leg(p, pal, (-17, hip_y), foot(-17, "bn"), far=False)
    if kind == "bat":
        s = pose.swipe
        paw = (26 + 10 * math.sin(s * math.pi), -30 + 28 * s)
        front_near = None
    else:
        front_near = foot(14, "fn")
    if front_near is not None:
        _leg(p, pal, (14, hip_y), front_near, far=False)

    # tail
    tw = pose.tail
    if run:
        tail = _curve((-26, -30 + bob), (-42, -32), (-52, -36 + 3 * tw), (-62, -42 + 5 * tw))
    elif walk:
        tail = _curve((-24, -31 + bob), (-38, -36), (-46 + 2 * tw, -50), (-40 + 5 * tw, -63))
    else:
        tail = _curve((-24, -31 + bob), (-38, -34), (-44 + 3 * tw, -50), (-35 + 6 * tw, -65))
    _tail(p, pal, tail)

    if run:
        _body(p, pal, 0, -27 + bob, 28, 12)
    else:
        _body(p, pal, 0, -27 + bob, 26, 13)

    if kind == "eat":
        crunch = abs(math.sin(pose.t * 9)) * 1.4
        draw_head(p, pal, 31, -14 + crunch, pose, tilt=22)
    elif run:
        draw_head(p, pal, 30, -38 + bob * 0.6, pose, tilt=6)
    elif kind == "bat":
        draw_head(p, pal, 27, -38, pose, tilt=8)
        _leg(p, pal, (14, hip_y), paw, far=False)
    else:
        draw_head(p, pal, 25, -42 + bob * 0.6, pose)


def _draw_sit(p: QPainter, pal: Palette, pose: Pose):
    breathe = math.sin(pose.t * 2.0) * 0.5
    groom = pose.kind == "groom"
    _shadow(p, 24)
    _leg(p, pal, (6, -16), (6, 0), far=True)
    # haunch
    _body(p, pal, -8, -14, 18, 14, belly=False)
    # back paw
    p.setPen(_pen(pal.outline, OUTLINE_W))
    p.setBrush(pal.socks or pal.points or pal.fur)
    p.drawEllipse(QPointF(-12, -2.5), 7.5, 3.4)
    # tail curled on the ground in front
    tw = pose.tail
    tail = _curve((-20, -6), (-36, -2), (-28, 3), (4 + 4 * tw, 0.5 - 2.5 * max(0, tw)))
    _tail(p, pal, tail)
    if not groom:
        _leg(p, pal, (13, -16), (13, 0), far=False)
    else:
        _leg(p, pal, (12, -16), (12, 0), far=True)
    # chest
    chest = _ellipse(5, -29 + breathe * 0.4, 12.5, 16 + breathe)

    def chest_deco():
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.belly)
        p.drawEllipse(QPointF(10, -24), 7.5, 12)
        if pal.stripe is not None:
            p.setPen(_pen(pal.stripe, 3.0))
            p.drawLine(QPointF(-6, -40), QPointF(-1, -36))
            p.drawLine(QPointF(-7, -32), QPointF(-1, -29))

    _fill_shape(p, pal, chest, pal.fur, chest_deco)
    if groom:
        lick = math.sin(pose.t * 9.0)
        draw_head(p, pal, 9, -48, pose, tilt=14)
        _leg(p, pal, (12, -30), (17 + lick, -42 + lick * 1.5), far=False)
    else:
        draw_head(p, pal, 9, -50 + breathe * 0.5, pose)


def _draw_lie(p: QPainter, pal: Palette, pose: Pose):
    sleep = pose.kind == "sleep"
    breathe = math.sin(pose.t * (1.5 if sleep else 2.0)) * 0.8
    tw = pose.tail
    _shadow(p, 30)
    if sleep:
        _body(p, pal, -4, -13, 27, 13 + breathe * 0.6, belly=False)
        tail = _curve((-28, -8), (-38, 4), (8, 7), (30 + 2 * tw, -1))
        _tail(p, pal, tail)
        draw_head(p, pal, 17, -14 + breathe * 0.3, pose, tilt=16)
    else:
        tail = _curve((-24, -8), (-38, -4), (-46, -2), (-56 + 2 * tw, -6 + 3 * tw))
        _tail(p, pal, tail)
        _body(p, pal, -2, -13, 28, 13 + breathe * 0.4, belly=False)
        p.setPen(_pen(pal.outline, OUTLINE_W))
        p.setBrush(pal.socks or pal.points or pal.fur)
        p.drawEllipse(QPointF(26, -3), 7, 3.4)
        draw_head(p, pal, 22, -25 + breathe * 0.3, pose)
        p.setPen(_pen(pal.outline, OUTLINE_W))
        p.setBrush(pal.socks or pal.points or pal.fur)
        p.drawEllipse(QPointF(33, -3), 7, 3.4)


def _draw_stretch(p: QPainter, pal: Palette, pose: Pose):
    tw = pose.tail
    _shadow(p, 32)
    _leg(p, pal, (-14, -28), (-14, 0), far=True)
    _leg(p, pal, (10, -12), (30, -2.5), far=True)
    _leg(p, pal, (-18, -28), (-18, 0), far=False)
    tail = _curve((-24, -34), (-36, -48), (-32, -66), (-20 + 5 * tw, -74))
    _tail(p, pal, tail)
    _body(p, pal, 0, -22, 27, 11.5, rotate=20)
    _leg(p, pal, (14, -12), (36, -2.5), far=False)
    draw_head(p, pal, 33, -20, pose, tilt=-6)


def _draw_crouch(p: QPainter, pal: Palette, pose: Pose):
    tw = pose.tail
    w = pose.wiggle
    _shadow(p, 30)
    _leg(p, pal, (-12 + w, -12), (-9, 0), far=True)
    _leg(p, pal, (20, -10), (24, 0), far=True)
    _leg(p, pal, (-16 + w, -12), (-13, 0), far=False)
    tail = _curve((-26 + w, -15), (-40, -13), (-48, -10), (-58, -12 + 5 * tw))
    _tail(p, pal, tail)
    _body(p, pal, w * 0.5, -16, 27, 11, rotate=-4)
    _leg(p, pal, (16, -10), (21, 0), far=False)
    draw_head(p, pal, 27, -25, pose)


def _draw_air(p: QPainter, pal: Palette, pose: Pose):
    tw = pose.tail
    falling = pose.angle > 0
    p.save()
    p.translate(0, -32)
    p.rotate(pose.angle)
    if falling:  # reach for the ground
        bf, bn, ff, fn = (-12, 18), (-17, 18), (18, 18), (14, 19)
    else:  # stretched out
        bf, bn, ff, fn = (-28, 12), (-32, 10), (32, 8), (30, 12)
    _leg(p, pal, (-12, 4), bf, far=True)
    _leg(p, pal, (18, 4), ff, far=True)
    _leg(p, pal, (-16, 4), bn, far=False)
    tail = _curve((-24, -2), (-40, -4), (-50, -12), (-60, -14 + 5 * tw))
    _tail(p, pal, tail)
    _body(p, pal, 0, 0, 27, 12)
    _leg(p, pal, (14, 4), fn, far=False)
    draw_head(p, pal, 27, -12, pose, tilt=-4)
    p.restore()


def _draw_held(p: QPainter, pal: Palette, pose: Pose):
    sw = math.sin(pose.t * 3.0)
    tw = pose.tail
    _leg(p, pal, (-5, -30), (-6 - sw, -12), far=True)
    _leg(p, pal, (-3, -52), (-2 - sw, -35), far=True)
    tail = _curve((0, -28), (2, -14), (-6, -8), (2 + 7 * tw, -1))
    _tail(p, pal, tail)
    _leg(p, pal, (5, -30), (6 + sw, -12), far=False)
    body = _ellipse(0, -46, 12.5, 20)

    def deco():
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.belly)
        p.drawEllipse(QPointF(2, -44), 7, 14)
        for col, x, y, w, h in pal.patches[:2]:
            p.setBrush(col)
            p.drawEllipse(QRectF(x * 0.4, -60 + y * 0.6 + 16, w * 0.6, h * 0.8))

    _fill_shape(p, pal, body, pal.fur, deco)
    _leg(p, pal, (6, -54), (9 + sw, -36), far=False)
    draw_head(p, pal, 0, -72, pose)


_DRAWERS = {
    "stand": _draw_standing,
    "walk": _draw_standing,
    "run": _draw_standing,
    "eat": _draw_standing,
    "bat": _draw_standing,
    "sit": _draw_sit,
    "groom": _draw_sit,
    "lie": _draw_lie,
    "sleep": _draw_lie,
    "stretch": _draw_stretch,
    "crouch": _draw_crouch,
    "air": _draw_air,
    "held": _draw_held,
}

# rough bounding boxes (x0, y0, x1, y1) for a right-facing cat, used for click masks
POSE_BOUNDS = {
    "stand": (-58, -88, 48, 5),
    "walk": (-58, -86, 48, 5),
    "run": (-70, -62, 52, 5),
    "eat": (-58, -86, 52, 5),
    "bat": (-58, -86, 52, 5),
    "sit": (-40, -75, 34, 5),
    "groom": (-40, -75, 34, 5),
    "lie": (-62, -50, 46, 5),
    "sleep": (-36, -36, 40, 5),
    "stretch": (-36, -82, 54, 5),
    "crouch": (-64, -46, 48, 5),
    "air": (-75, -96, 75, 30),
    "held": (-26, -95, 30, 5),
}

# where the head is (for hearts, zzz, speech bubbles)
HEAD_POS = {
    "stand": (25, -42),
    "walk": (25, -42),
    "run": (30, -38),
    "eat": (31, -14),
    "bat": (27, -38),
    "sit": (9, -50),
    "groom": (9, -48),
    "lie": (22, -25),
    "sleep": (17, -14),
    "stretch": (33, -20),
    "crouch": (27, -25),
    "air": (22, -48),
    "held": (0, -72),
}


def draw_cat(p: QPainter, pal: Palette, pose: Pose):
    _DRAWERS.get(pose.kind, _draw_standing)(p, pal, pose)


# --------------------------------------------------------------------------- effects


def heart_path(size: float) -> QPainterPath:
    s = size
    path = QPainterPath(QPointF(0, -0.25 * s))
    path.cubicTo(QPointF(0, -0.48 * s), QPointF(-0.5 * s, -0.58 * s), QPointF(-0.5 * s, -0.15 * s))
    path.cubicTo(QPointF(-0.5 * s, 0.15 * s), QPointF(-0.2 * s, 0.3 * s), QPointF(0, 0.5 * s))
    path.cubicTo(QPointF(0.2 * s, 0.3 * s), QPointF(0.5 * s, 0.15 * s), QPointF(0.5 * s, -0.15 * s))
    path.cubicTo(QPointF(0.5 * s, -0.58 * s), QPointF(0, -0.48 * s), QPointF(0, -0.25 * s))
    return path


def draw_effect(p: QPainter, kind: str, x: float, y: float, alpha: float, size: float, text: str = ""):
    p.save()
    p.translate(x, y)
    a = max(0, min(255, int(alpha * 255)))
    if kind == "heart":
        col = QColor(240, 70, 100, a)
        p.setPen(_pen(QColor(150, 30, 60, a), 0.8))
        p.setBrush(col)
        p.drawPath(heart_path(size))
    elif kind in ("z", "text", "mark"):
        font = QFont()
        font.setBold(True)
        font.setPixelSize(max(1, int(size)))
        p.setFont(font)
        col = {"z": QColor(90, 120, 200, a), "mark": QColor(230, 70, 50, a)}.get(kind, QColor(60, 60, 60, a))
        p.setPen(col)
        p.drawText(QRectF(-20, -size, 40, size * 1.4), Qt.AlignmentFlag.AlignCenter, text or "z")
    elif kind == "sparkle":
        p.setPen(_pen(QColor(255, 200, 60, a), 1.2))
        for ang in range(0, 180, 45):
            r = math.radians(ang)
            dx, dy = math.cos(r) * size * 0.5, math.sin(r) * size * 0.5
            p.drawLine(QPointF(-dx, -dy), QPointF(dx, dy))
    p.restore()


def draw_bubble(p: QPainter, x: float, y: float, text: str, alpha: float = 1.0):
    """Speech bubble whose tail points down at (x, y)."""
    font = QFont()
    font.setPixelSize(9)
    font.setBold(True)
    p.setFont(font)
    width = max(26.0, p.fontMetrics().horizontalAdvance(text) + 12.0)
    height = 15.0
    a = int(255 * max(0.0, min(1.0, alpha)))
    rect = QRectF(x - width / 2, y - 6 - height, width, height)
    path = QPainterPath()
    path.addRoundedRect(rect, 6, 6)
    tail = QPainterPath(QPointF(x - 3.5, rect.bottom() - 0.5))
    tail.lineTo(QPointF(x, y))
    tail.lineTo(QPointF(x + 3.5, rect.bottom() - 0.5))
    tail.closeSubpath()
    path = path.united(tail)
    p.setPen(_pen(QColor(60, 50, 50, a), 1.0))
    p.setBrush(QColor(255, 255, 255, int(a * 0.95)))
    p.drawPath(path)
    p.setPen(QColor(50, 40, 40, a))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def bubble_rect(x: float, y: float, text: str) -> QRectF:
    width = max(26.0, len(text) * 6.5 + 12.0)
    return QRectF(x - width / 2 - 2, y - 23, width + 4, 25)


# --------------------------------------------------------------------------- toys


def draw_yarn(p: QPainter, radius: float, angle: float, color: QColor):
    r = radius
    p.save()
    p.rotate(angle)
    dark = color.darker(135)
    # loose strand
    p.setPen(_pen(dark, 1.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    strand = QPainterPath(QPointF(r * 0.6, r * 0.75))
    strand.cubicTo(QPointF(r * 1.3, r * 1.2), QPointF(r * 1.5, r * 0.4), QPointF(r * 1.9, r * 0.9))
    p.drawPath(strand)
    p.setPen(_pen(dark, 1.4))
    p.setBrush(color)
    p.drawEllipse(QPointF(0, 0), r, r)
    p.save()
    p.setClipPath(_ellipse(0, 0, r, r))
    p.setPen(_pen(dark, 1.1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(-3, 4):
        off = i * r * 0.32
        p.drawEllipse(QPointF(off, 0), r * 0.35, r * 1.2)
    p.setPen(_pen(color.lighter(130), 1.0))
    for i in range(-2, 3):
        off = i * r * 0.38
        path = QPainterPath(QPointF(-r, off))
        path.quadTo(QPointF(0, off - r * 0.5), QPointF(r, off))
        p.drawPath(path)
    p.restore()
    p.restore()


def draw_fish(p: QPainter, length: float, bites: int = 0):
    """A little fish treat centred at the origin, facing right."""
    L = length
    p.save()
    body = QPainterPath(QPointF(L * 0.5, 0))
    body.cubicTo(QPointF(L * 0.3, -L * 0.32), QPointF(-L * 0.25, -L * 0.3), QPointF(-L * 0.32, 0))
    body.cubicTo(QPointF(-L * 0.25, L * 0.3), QPointF(L * 0.3, L * 0.32), QPointF(L * 0.5, 0))
    tail = QPainterPath(QPointF(-L * 0.28, 0))
    tail.lineTo(QPointF(-L * 0.55, -L * 0.22))
    tail.lineTo(QPointF(-L * 0.5, 0))
    tail.lineTo(QPointF(-L * 0.55, L * 0.22))
    tail.closeSubpath()
    shape = body.united(tail)
    for i in range(bites):
        bite = QPainterPath()
        bx = L * 0.5 - i * L * 0.22
        bite.addEllipse(QPointF(bx, -L * 0.05 * (1 if i % 2 else -1)), L * 0.17, L * 0.2)
        shape = shape.subtracted(bite)
    p.setPen(_pen(QColor("#2f4a66"), 1.1))
    p.setBrush(QColor("#7fb2e5"))
    p.drawPath(shape)
    p.save()
    p.setClipPath(shape)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#d6ebff"))
    p.drawEllipse(QPointF(L * 0.05, L * 0.12), L * 0.3, L * 0.1)
    p.restore()
    if bites < 1:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#17202a"))
        p.drawEllipse(QPointF(L * 0.3, -L * 0.06), L * 0.045, L * 0.045)
    p.restore()


def draw_laser(p: QPainter, radius: float, pulse: float):
    glow = QColor(255, 40, 40, int(70 + 50 * pulse))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(QPointF(0, 0), radius * (1.0 + 0.25 * pulse), radius * (1.0 + 0.25 * pulse))
    p.setBrush(QColor(255, 60, 60))
    p.drawEllipse(QPointF(0, 0), radius * 0.5, radius * 0.5)
    p.setBrush(QColor(255, 230, 230))
    p.drawEllipse(QPointF(0, 0), radius * 0.22, radius * 0.22)


def make_icon_image(size: int = 256, palette=None):
    """Render a cat face to a QImage (used for tray / window / packaging icons)."""
    from PySide6.QtGui import QImage

    from .palettes import DEFAULT_PALETTE, get_palette

    pal = palette or get_palette(DEFAULT_PALETTE)
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    maned = pal.mane is not None
    p.translate(size / 2, size * (0.52 if maned else 0.58))
    s = size / (56.0 if maned else 44.0)
    p.scale(s, s)
    p.translate(-1, 0)
    draw_head(p, pal, 0, 0, Pose(eyes="open", look_x=0.3))
    p.end()
    return img
