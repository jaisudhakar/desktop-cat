"""The world: owns every cat and toy, runs the clock, knows the screens."""
from __future__ import annotations

import random
from typing import NamedTuple

from PySide6.QtCore import QElapsedTimer, QObject, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication

from .cat import Cat
from .palettes import PALETTES
from .sprite import SpriteWindow, is_x11
from .toys import Fish, LaserDot, YarnBall

NAMES = (
    "Mochi", "Luna", "Biscuit", "Pumpkin", "Ziggy", "Nori", "Tofu", "Pepper", "Miso",
    "Olive", "Sushi", "Ginger", "Pixel", "Noodle", "Mango", "Socks", "Waffles", "Bean",
)  # fmt: skip

MAX_CATS = 12
MAX_TOYS = 6


class Area(NamedTuple):
    left: float
    top: float
    right: float
    floor: float


class Playground(QObject):
    changed = Signal()

    def __init__(self, settings, headless: bool = False):
        super().__init__()
        self.settings = settings
        self.headless = headless
        self.cats: list[Cat] = []
        self.toys: list[YarnBall] = []
        self.foods: list[Fish] = []
        self.laser: LaserDot | None = None
        self.hidden = False
        self.menu_builder = None  # set by the app: callable(cat, toy) -> QMenu
        self._areas: list[QRect] = []
        self._watched: set[int] = set()
        self._raise_acc = 0.0
        self._save_pending = False

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)
        self.clock = QElapsedTimer()

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(1500)
        self._save_timer.timeout.connect(self.save)

        if not headless:
            app = QGuiApplication.instance()
            app.screenAdded.connect(self._screens_changed)
            app.screenRemoved.connect(self._screens_changed)
            app.primaryScreenChanged.connect(self._screens_changed)
        self._screens_changed()

    # ------------------------------------------------------------------ screens

    def _screens_changed(self, *_):
        if self.headless:
            return
        for screen in QGuiApplication.screens():
            if id(screen) not in self._watched:
                self._watched.add(id(screen))
                screen.availableGeometryChanged.connect(self._refresh_areas)
                screen.geometryChanged.connect(self._refresh_areas)
        self._refresh_areas()

    def _refresh_areas(self, *_):
        self._areas = [s.availableGeometry() for s in QGuiApplication.screens()] or [QRect(0, 0, 1280, 720)]

    def set_areas(self, rects):
        """For tests: replace the screens with plain rectangles."""
        self._areas = list(rects)

    def area_at(self, x: float, y: float) -> Area:
        best, best_d = None, None
        for r in self._areas:
            if r.left() <= x <= r.right() + 1 and r.top() <= y <= r.bottom() + 1:
                best = r
                break
            dx = max(r.left() - x, 0, x - r.right())
            dy = max(r.top() - y, 0, y - r.bottom())
            d = dx * dx + dy * dy
            if best_d is None or d < best_d:
                best, best_d = r, d
        r = best or QRect(0, 0, 1280, 720)
        return Area(float(r.left()), float(r.top()), float(r.right() + 1), float(r.bottom() + 1))

    def primary_area(self) -> Area:
        if self.headless:
            r = self._areas[0]
        else:
            r = QGuiApplication.primaryScreen().availableGeometry()
        return Area(float(r.left()), float(r.top()), float(r.right() + 1), float(r.bottom() + 1))

    # ------------------------------------------------------------------ entities

    @property
    def scale(self) -> float:
        return self.settings.scale

    def create_window(self, entity, input_transparent: bool = False):
        if self.headless:
            return None
        win = SpriteWindow(entity, input_transparent=input_transparent)
        return win

    def _show(self, entity):
        entity.sync_window()
        if entity.window is not None and not self.hidden:
            entity.window.show()
            entity.window.raise_()

    def entities(self):
        yield from self.cats
        yield from self.toys
        yield from self.foods
        if self.laser is not None:
            yield self.laser

    def unused_name(self) -> str:
        used = {c.name for c in self.cats}
        free = [n for n in NAMES if n not in used]
        return random.choice(free) if free else f"Cat {len(self.cats) + 1}"

    def add_cat(self, coat: str | None = None, name: str | None = None, save: bool = True, drop: bool = True):
        if len(self.cats) >= MAX_CATS:
            return None
        coat = coat if coat in PALETTES else random.choice(list(PALETTES))
        area = self.primary_area()
        x = random.uniform(area.left + 100, area.right - 100)
        # new cats drop in from a little above the floor
        y = area.floor - (random.uniform(150, 300) if drop else 0)
        cat = Cat(self, coat, name or self.unused_name(), x=x, y=y if drop else None)
        self.cats.append(cat)
        self._show(cat)
        if save:
            self.request_save()
        self.changed.emit()
        return cat

    def remove_cat(self, cat: Cat):
        if cat in self.cats:
            self.cats.remove(cat)
            for food in self.foods:
                if food.claimed_by is cat:
                    food.claimed_by = None
            cat.close()
            self.request_save()
            self.changed.emit()

    def toss_yarn(self):
        if len(self.toys) >= MAX_TOYS:
            oldest = self.toys.pop(0)
            oldest.close()
        area = self.primary_area()
        s = self.scale
        from_left = random.random() < 0.5
        x = area.left + 40 * s if from_left else area.right - 40 * s
        y = area.floor - (area.floor - area.top) * 0.45
        vx = random.uniform(500, 900) * s * (1 if from_left else -1)
        ball = YarnBall(self, x, y, vx, -random.uniform(300, 600) * s)
        self.toys.append(ball)
        self._show(ball)

    def drop_fish(self, near: Cat | None = None):
        if len(self.foods) >= MAX_TOYS:
            return
        if near is not None:
            area = self.area_at(near.x, near.y - 4)
            x = near.x + near.facing * random.uniform(60, 140) * self.scale
        else:
            area = self.primary_area()
            x = random.uniform(area.left + 80, area.right - 80)
        x = min(max(x, area.left + 30), area.right - 30)
        fish = Fish(self, x, area.top + 20, random.uniform(-60, 60), 0)
        self.foods.append(fish)
        self._show(fish)

    def remove_food(self, fish: Fish):
        if fish in self.foods:
            self.foods.remove(fish)
            fish.close()

    def remove_toy(self, toy):
        if toy in self.toys:
            self.toys.remove(toy)
            toy.close()
        else:
            self.remove_food(toy)

    def clear_toys(self):
        for toy in list(self.toys):
            self.remove_toy(toy)
        for fish in list(self.foods):
            self.remove_food(fish)
        self.set_laser(False)

    def set_laser(self, on: bool):
        if on and self.laser is None:
            self.laser = LaserDot(self)
            self.laser.update(0)
            self._show(self.laser)
        elif not on and self.laser is not None:
            self.laser.close()
            self.laser = None
        self.changed.emit()

    def set_hidden(self, hidden: bool):
        self.hidden = hidden
        for e in self.entities():
            if e.window is not None:
                e.window.setVisible(not hidden)
        if hidden:
            self.timer.stop()
        else:
            self.start()
        self.changed.emit()

    def set_scale(self, scale: float):
        self.settings.scale = scale
        for e in self.entities():
            e.sync_window()
        self.request_save()
        self.changed.emit()

    # ------------------------------------------------------------------ queries used by cats

    def laser_point(self):
        if self.laser is None:
            return None
        return self.laser.point

    def nearest_toy(self, cat: Cat):
        area = self.area_at(cat.x, cat.y - 4)
        best, best_d = None, None
        for toy in self.toys:
            if not (area.left <= toy.x <= area.right):
                continue
            d = abs(toy.x - cat.x)
            if best_d is None or d < best_d:
                best, best_d = toy, d
        return best

    def claim_food(self, cat: Cat):
        """The nearest fish lying on the floor that no other cat is after."""
        area = self.area_at(cat.x, cat.y - 4)
        best, best_d = None, None
        for fish in self.foods:
            if fish.held or not fish.on_ground:
                continue
            if fish.claimed_by is not None and fish.claimed_by is not cat and fish.claimed_by in self.cats:
                continue
            if not (area.left <= fish.x <= area.right):
                continue
            d = abs(fish.x - cat.x)
            if best_d is None or d < best_d:
                best, best_d = fish, d
        if best is not None:
            best.claimed_by = cat
        return best

    def show_menu(self, cat, global_pos, toy=None):
        if self.menu_builder is None:
            return
        menu = self.menu_builder(cat, toy)
        menu.exec(global_pos)
        menu.deleteLater()

    # ------------------------------------------------------------------ clock

    def start(self):
        self.clock.restart()
        self.timer.start()

    def stop(self):
        self.timer.stop()

    def step(self, dt: float):
        for e in list(self.entities()):
            e.update(dt)

    def tick(self):
        dt = self.clock.restart() / 1000.0
        dt = max(0.001, min(dt, 0.05))
        self.step(dt)
        for e in list(self.entities()):
            e.sync_window()
        # calm world -> lower frame rate to save power
        calm = (
            self.laser is None
            and all(c.is_calm() for c in self.cats)
            and all(not t.moving() for t in self.toys)
            and all(f.on_ground or f.held for f in self.foods)
        )
        self.timer.setInterval(40 if calm else 16)
        # keep above other windows on X11 (override-redirect windows aren't stacked by the WM)
        if is_x11():
            self._raise_acc += dt
            if self._raise_acc > 2.0:
                self._raise_acc = 0.0
                for e in self.entities():
                    if e.window is not None and e.window.isVisible() and not getattr(e, "held", False):
                        e.window.raise_()

    # ------------------------------------------------------------------ persistence

    def request_save(self):
        if self.headless:
            return
        self._save_timer.start()

    def save(self):
        self.settings.cats = [{"coat": c.coat, "name": c.name} for c in self.cats]
        self.settings.save()

    def shutdown(self):
        self.timer.stop()
        self.save()
        for e in list(self.entities()):
            e.close()
