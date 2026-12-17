"""Things to play with: a yarn ball, fish treats and a laser dot."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCursor

from .drag import DragTracker
from .render import draw_fish, draw_laser, draw_yarn

GRAVITY = 2200.0
YARN_COLORS = ("#e0567a", "#5b8def", "#57b86a", "#f0a030", "#9a6ee0")


class _Throwable:
    """Shared physics + drag-and-throw for small objects."""

    base_radius = 12.0
    bounce = 0.55
    friction = 1.8  # per second, while rolling on the floor
    box = 60.0  # window size in units

    def __init__(self, world, x: float, y: float, vx: float = 0.0, vy: float = 0.0):
        self.world = world
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.angle = 0.0
        self.held = False
        self.on_ground = False
        self.drag = DragTracker()
        self.window = world.create_window(self)

    @property
    def s(self) -> float:
        return self.world.scale

    @property
    def radius(self) -> float:
        return self.base_radius * self.s

    def moving(self) -> bool:
        fast = 40 * self.s
        return abs(self.vx) > fast or (not self.on_ground and abs(self.vy) > fast)

    def kick(self, vx: float, vy: float):
        if self.held:
            return
        self.vx, self.vy = vx, vy
        self.on_ground = False

    def update(self, dt: float):
        if self.held:
            return
        s = self.s
        r = self.radius
        area = self.world.area_at(self.x, self.y)
        self.vy += GRAVITY * s * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        floor = area.floor - r
        if self.y >= floor:
            self.y = floor
            if self.vy > 120 * s:
                self.vy = -self.vy * self.bounce
                self.on_ground = False
            else:
                self.vy = 0.0
                self.on_ground = True
            self.vx *= max(0.0, 1.0 - self.friction * dt)
            if abs(self.vx) < 4 * s:
                self.vx = 0.0
        else:
            self.on_ground = False
        if self.x < area.left + r:
            self.x = area.left + r
            self.vx = abs(self.vx) * 0.7
        elif self.x > area.right - r:
            self.x = area.right - r
            self.vx = -abs(self.vx) * 0.7
        if self.y < area.top + r:
            self.y = area.top + r
            self.vy = abs(self.vy) * 0.5
        self.spin(dt)

    def spin(self, dt: float):
        self.angle += math.degrees(self.vx * dt / max(1.0, self.radius))

    # window
    def window_rect(self):
        s = self.s
        size = int(self.box * s)
        return int(round(self.x - size / 2)), int(round(self.y - size / 2)), size, size

    def sync_window(self):
        if self.window is None:
            return
        self.window.place(*self.window_rect())
        size = self.box * self.s
        r = self.radius * 1.25
        self.window.apply_mask([(int(size / 2 - r), int(size / 2 - r), int(2 * r), int(2 * r))])
        self.window.update()

    def close(self):
        if self.window is not None:
            self.window.hide()
            self.window.deleteLater()
            self.window = None

    # mouse
    def on_press(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        gp = event.globalPosition()
        self.drag.press(gp.x(), gp.y(), self.x - gp.x(), self.y - gp.y())
        self.held = True
        self.vx = self.vy = 0.0

    def on_move(self, event):
        gp = event.globalPosition()
        self.drag.move(gp.x(), gp.y())
        if self.drag.pressing:
            self.x = gp.x() + self.drag.offset[0]
            self.y = gp.y() + self.drag.offset[1]
            self.sync_window()

    def on_release(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        gp = event.globalPosition()
        was_drag, vx, vy = self.drag.release(gp.x(), gp.y())
        self.held = False
        self.on_ground = False
        limit = 3000 * self.s
        if was_drag:
            self.vx = max(-limit, min(limit, vx))
            self.vy = max(-limit, min(limit, vy))
        else:
            self.clicked()

    def clicked(self):
        self.kick(random.choice((-1, 1)) * 250 * self.s, -500 * self.s)

    def on_context_menu(self, event):
        self.world.show_menu(None, event.globalPos(), toy=self)


class YarnBall(_Throwable):
    base_radius = 12.0
    bounce = 0.55
    friction = 1.2
    box = 60.0

    def __init__(self, world, x, y, vx=0.0, vy=0.0, color: str | None = None):
        self.color = QColor(color or random.choice(YARN_COLORS))
        super().__init__(world, x, y, vx, vy)

    def paint(self, p):
        s = self.s
        p.translate(self.box * s / 2, self.box * s / 2)
        p.scale(s, s)
        draw_yarn(p, self.base_radius, self.angle, self.color)


class Fish(_Throwable):
    """A treat.  Cats claim the nearest fish on the floor and eat it."""

    base_radius = 8.0
    bounce = 0.2
    friction = 6.0
    box = 50.0

    def __init__(self, world, x, y, vx=0.0, vy=0.0):
        super().__init__(world, x, y, vx, vy)
        self.bites = 0
        self.claimed_by = None
        self.flip = random.choice((-1, 1))

    def spin(self, dt: float):
        if self.on_ground:
            self.angle = 0.0
        else:
            self.angle += dt * 200 * (1 if self.vx >= 0 else -1)

    def on_press(self, event):
        super().on_press(event)
        self.claimed_by = None

    def clicked(self):
        pass

    def paint(self, p):
        s = self.s
        p.translate(self.box * s / 2, self.box * s / 2)
        p.scale(s, s)
        p.rotate(self.angle)
        p.scale(self.flip, 1)
        draw_fish(p, 30, self.bites)


class LaserDot:
    """A red dot that follows the mouse pointer.  It never takes clicks."""

    box = 28.0

    def __init__(self, world):
        self.world = world
        self.t = 0.0
        self.x, self.y = 0.0, 0.0
        self.window = world.create_window(self, input_transparent=True)
        self.held = False

    @property
    def s(self) -> float:
        return self.world.scale

    def update(self, dt: float):
        self.t += dt
        pos = QCursor.pos()
        self.x, self.y = float(pos.x()), float(pos.y())

    def window_rect(self):
        size = int(self.box * self.s)
        # sit a little below-right of the pointer tip so it doesn't hide it
        return int(self.x - size / 2 + 6), int(self.y - size / 2 + 6), size, size

    @property
    def point(self) -> tuple[float, float]:
        return self.x + 6, self.y + 6

    def sync_window(self):
        if self.window is None:
            return
        self.window.place(*self.window_rect())
        self.window.update()

    def paint(self, p):
        s = self.s
        p.translate(self.box * s / 2, self.box * s / 2)
        p.scale(s, s)
        draw_laser(p, 6.5, (math.sin(self.t * 12) + 1) / 2)

    def close(self):
        if self.window is not None:
            self.window.hide()
            self.window.deleteLater()
            self.window = None
