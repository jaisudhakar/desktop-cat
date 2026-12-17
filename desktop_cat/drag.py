"""Tiny helper to tell clicks from drags and to measure throw velocity."""
from __future__ import annotations

import time
from collections import deque


class DragTracker:
    THRESHOLD = 6.0  # pixels the mouse must travel before a press becomes a drag

    def __init__(self):
        self.pressing = False
        self.dragging = False
        self.start = (0.0, 0.0)
        self.offset = (0.0, 0.0)
        self._samples: deque = deque(maxlen=8)

    def press(self, gx: float, gy: float, ox: float = 0.0, oy: float = 0.0):
        self.pressing = True
        self.dragging = False
        self.start = (gx, gy)
        self.offset = (ox, oy)
        self._samples.clear()
        self._samples.append((time.monotonic(), gx, gy))

    def move(self, gx: float, gy: float) -> bool:
        """Returns True on the move that turns the press into a drag."""
        if not self.pressing:
            return False
        self._samples.append((time.monotonic(), gx, gy))
        if not self.dragging:
            dx, dy = gx - self.start[0], gy - self.start[1]
            if dx * dx + dy * dy >= self.THRESHOLD**2:
                self.dragging = True
                return True
        return False

    def velocity(self) -> tuple[float, float]:
        if len(self._samples) < 2:
            return 0.0, 0.0
        t1, x1, y1 = self._samples[-1]
        # use the oldest sample that is no more than 0.1 s old
        for t0, x0, y0 in self._samples:
            if t1 - t0 <= 0.1:
                break
        dt = t1 - t0
        if dt <= 1e-4:
            return 0.0, 0.0
        return (x1 - x0) / dt, (y1 - y0) / dt

    def release(self, gx: float, gy: float) -> tuple[bool, float, float]:
        """Returns (was_drag, vx, vy)."""
        if self.pressing:
            self._samples.append((time.monotonic(), gx, gy))
        was_drag = self.dragging
        vx, vy = self.velocity() if was_drag else (0.0, 0.0)
        self.pressing = False
        self.dragging = False
        return was_drag, vx, vy
