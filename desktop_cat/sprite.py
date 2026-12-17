"""A frameless, transparent, always-on-top window that an entity draws itself into."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QWidget


def is_x11() -> bool:
    return QGuiApplication.platformName() == "xcb"


def _use_bypass() -> bool:
    return is_x11() and os.environ.get("DESKTOP_CAT_X11_BYPASS", "1") != "0"


class SpriteWindow(QWidget):
    """Hosts one entity (cat, toy, laser dot).

    The entity must provide ``paint(painter)`` and may provide ``on_press``,
    ``on_move``, ``on_release``, ``on_double_click`` and ``on_context_menu``
    taking the Qt event.
    """

    def __init__(self, entity, input_transparent: bool = False):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        if _use_bypass():
            flags |= Qt.WindowType.X11BypassWindowManagerHint
        if input_transparent:
            flags |= Qt.WindowType.WindowTransparentForInput
        super().__init__(None, flags)
        self.entity = entity
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        if input_transparent:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMouseTracking(False)
        self._mask_key = None
        self._geom = QRect()

    # ---------------------------------------------------------------- geometry

    def place(self, x: int, y: int, w: int, h: int):
        if self._geom.x() == x and self._geom.y() == y and self._geom.width() == w and self._geom.height() == h:
            return
        if self._geom.width() != w or self._geom.height() != h:
            self.setGeometry(x, y, w, h)
        else:
            self.move(QPoint(x, y))
        self._geom = QRect(x, y, w, h)

    def apply_mask(self, rects):
        """Restrict the clickable area (only needed on X11, where transparent
        pixels would otherwise swallow clicks).  ``rects`` are window-local
        (x, y, w, h) tuples."""
        if not is_x11():
            return
        key = tuple(rects)
        if key == self._mask_key:
            return
        self._mask_key = key
        region = QRegion()
        for x, y, w, h in rects:
            region = region.united(QRegion(int(x), int(y), max(1, int(w)), max(1, int(h))))
        self.setMask(region)

    # ---------------------------------------------------------------- events

    def paintEvent(self, event):  # noqa: N802 (Qt naming)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        try:
            self.entity.paint(p)
        finally:
            p.end()

    def _forward(self, name, event):
        handler = getattr(self.entity, name, None)
        if handler is not None:
            handler(event)
            event.accept()
        else:
            event.ignore()

    def mousePressEvent(self, event):  # noqa: N802
        self._forward("on_press", event)

    def mouseMoveEvent(self, event):  # noqa: N802
        self._forward("on_move", event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._forward("on_release", event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        self._forward("on_double_click", event)

    def contextMenuEvent(self, event):  # noqa: N802
        self._forward("on_context_menu", event)


IS_WINDOWS = sys.platform.startswith("win")
