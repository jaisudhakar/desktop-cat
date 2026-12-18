"""The cat: a small state machine with physics, drawn by :mod:`render`."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QRectF

from .drag import DragTracker
from .edition import EDITION
from .palettes import get_palette
from .render import HEAD_POS, POSE_BOUNDS, Pose, bubble_rect, draw_bubble, draw_cat, draw_effect

# window size in units, and how far below the ground line the window extends
CAT_W, CAT_H, FOOT = 172, 152, 8

GRAVITY = 2200.0
WALK_SPEED = 55.0
RUN_SPEED = 240.0
GRAB_HEIGHT = 80.0  # where the cat is held (scruff), above its feet when dangling

MEOWS = EDITION.calls
HAPPY = EDITION.happy

POSE_FOR_STATE = {
    "stand": "stand",
    "walk": "walk",
    "run": "run",
    "chase": "run",
    "sit": "sit",
    "watch": "sit",
    "groom": "groom",
    "lie": "lie",
    "sleep": "sleep",
    "stretch": "stretch",
    "eat": "eat",
    "bat": "bat",
    "crouch": "crouch",
    "land": "crouch",
    "held": "held",
    "air": "air",
}

BUSY_STATES = ("eat", "bat", "crouch", "land")


def _sign(v: float) -> int:
    return 1 if v >= 0 else -1


class Cat:
    def __init__(self, world, coat: str, name: str, x: float | None = None, y: float | None = None):
        self.world = world
        self.coat = coat
        self.palette = get_palette(coat)
        self.name = name

        area = world.area_at(x if x is not None else 0, y if y is not None else 0)
        self.x = x if x is not None else random.uniform(area.left + 80, area.right - 80)
        self.y = y if y is not None else area.floor
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = y is None or y >= area.floor
        self.facing = random.choice((-1, 1))

        self.state = "stand" if self.on_ground else "air"
        self.state_time = 0.0
        self.state_dur = 1.0
        self.target_x = self.x
        self.pounce_target: tuple[float, float] | None = None
        self.food = None

        self.energy = random.uniform(0.6, 1.0)
        self.interest = 1.0  # in toys
        self.happy = 0.0
        self.annoy = 0.0
        self.held = False
        self.held_time = 0.0
        self.jump_cd = 0.0
        self.bat_cd = 0.0

        self.t = random.uniform(0, 10)
        self.phase = 0.0
        self.tail_t = random.uniform(0, 10)
        self.blink_in = random.uniform(1.5, 4.0)
        self.blink_left = 0.0
        self.look_x = 0.0
        self.look_y = 0.0
        self.look_in = 1.0
        self.z_in = 0.5

        self.effects: list[dict] = []
        self.bubble: tuple[str, float] | None = None  # (text, seconds left)

        self.drag = DragTracker()
        self.window = world.create_window(self)
        if self.window is not None:
            self.window.setToolTip(name)

    # ------------------------------------------------------------------ helpers

    @property
    def s(self) -> float:
        return self.world.scale

    def set_state(self, state: str, duration: float = 1.0):
        self.state = state
        self.state_time = 0.0
        self.state_dur = duration

    def _done(self) -> bool:
        return self.state_time >= self.state_dur

    def say(self, text: str, seconds: float = 1.8):
        self.bubble = (text, seconds)

    def emit(self, kind: str, count: int = 1, text: str = "", size: float = 9.0):
        hx, hy = self._head()
        for i in range(count):
            self.effects.append(
                {
                    "kind": kind,
                    "x": hx + random.uniform(-6, 6) + (8 * self.facing if kind == "z" else 0),
                    "y": hy - 12 - i * 6,
                    "vx": random.uniform(-6, 6) + (6 * self.facing if kind == "z" else 0),
                    "vy": -random.uniform(14, 24),
                    "life": 0.0,
                    "max": 1.4 + random.uniform(0, 0.4),
                    "size": size,
                    "text": text,
                }
            )

    def _head(self) -> tuple[float, float]:
        hx, hy = HEAD_POS.get(self.pose_kind(), (25, -42))
        return hx * self.facing, hy

    def pose_kind(self) -> str:
        if not self.on_ground and not self.held:
            return "air"
        return POSE_FOR_STATE.get(self.state, "stand")

    def is_calm(self) -> bool:
        return self.on_ground and not self.held and self.state in ("sit", "lie", "sleep", "groom", "stand", "watch")

    # ------------------------------------------------------------------ update

    def update(self, dt: float):
        self.t += dt
        self.state_time += dt
        self.jump_cd = max(0.0, self.jump_cd - dt)
        self.bat_cd = max(0.0, self.bat_cd - dt)
        self.happy = max(0.0, self.happy - dt)
        self.annoy = max(0.0, self.annoy - dt * 0.6)
        self.interest = min(1.0, self.interest + 0.035 * dt)
        self._animate(dt)

        if self.held:
            self.held_time += dt
            return

        area = self.world.area_at(self.x, self.y - 4)
        if not self.on_ground:
            self._physics(dt, area)
            return

        if self.y < area.floor - 2:  # floor dropped away (screen change, taskbar moved…)
            self.on_ground = False
            self.vx, self.vy = 0.0, 0.0
            self.set_state("air")
            return
        self.y = area.floor
        self.x = min(max(self.x, area.left + 30 * self.s), area.right - 30 * self.s)

        if self.state == "sleep":
            self.energy = min(1.0, self.energy + 0.03 * dt)
        else:
            drain = 0.022 if self.state in ("run", "chase", "bat", "crouch") else 0.005
            self.energy = max(0.0, self.energy - drain * dt)

        if self.state not in BUSY_STATES and self._react(dt, area):
            return
        getattr(self, "_st_" + self.state, self._st_stand)(dt, area)

    def _animate(self, dt: float):
        # tail sway: lazy when calm, twitchy when hunting
        speed = 6.0 if self.state in ("crouch", "watch", "chase") else 1.6
        self.tail_t += dt * speed
        # blinking
        if self.blink_left > 0:
            self.blink_left -= dt
        else:
            self.blink_in -= dt
            if self.blink_in <= 0:
                self.blink_left = 0.13
                self.blink_in = random.uniform(2.0, 5.5)
        # looking around while idle
        self.look_in -= dt
        if self.look_in <= 0 and self.state in ("stand", "sit", "lie"):
            self.look_in = random.uniform(1.0, 3.0)
            self.look_x = random.choice((-0.8, 0.0, 0.5, 1.0))
            self.look_y = random.choice((-0.6, 0.0, 0.0, 0.4))
        # floating effects
        for e in self.effects:
            e["life"] += dt
            e["x"] += e["vx"] * dt
            e["y"] += e["vy"] * dt
            if e["kind"] == "z":
                e["size"] += dt * 5
        self.effects = [e for e in self.effects if e["life"] < e["max"]]
        if self.bubble is not None:
            text, left = self.bubble
            left -= dt
            self.bubble = (text, left) if left > 0 else None
        if self.state == "sleep":
            self.z_in -= dt
            if self.z_in <= 0:
                self.z_in = 1.3
                self.emit("z", text="z", size=7)

    # ------------------------------------------------------------------ physics

    def _jump(self, vx: float, vy: float):
        self.on_ground = False
        self.vx, self.vy = vx, vy
        self.jump_cd = 0.9
        if abs(vx) > 5:
            self.facing = _sign(vx)
        self.set_state("air")

    def _physics(self, dt: float, area):
        s = self.s
        self.vy += GRAVITY * s * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        margin = 30 * s
        if self.x < area.left + margin:
            self.x = area.left + margin
            self.vx = abs(self.vx) * 0.35
        elif self.x > area.right - margin:
            self.x = area.right - margin
            self.vx = -abs(self.vx) * 0.35
        top = area.top + 100 * s
        if self.y < top:
            self.y = top
            self.vy = max(self.vy, 0.0)
        if abs(self.vx) > 40 * s:
            self.facing = _sign(self.vx)

        # swat toys we fly into
        hx, hy = self._head()
        for toy in self.world.toys:
            if toy.held:
                continue
            dx = toy.x - (self.x + hx * s)
            dy = toy.y - (self.y + hy * s)
            if dx * dx + dy * dy < (toy.radius + 22 * s) ** 2 and self.bat_cd <= 0:
                toy.kick(self.vx * 0.5 + self.facing * 260 * s, -random.uniform(300, 600) * s)
                self.bat_cd = 0.4
                self.interest -= 0.1

        if self.y >= area.floor:
            impact = self.vy
            self.y = area.floor
            self.vx = self.vy = 0.0
            self.on_ground = True
            self.jump_cd = 0.5
            self.set_state("land", 0.16)
            if impact > 1700 * s:
                self.say(random.choice(EDITION.startled), 1.4)

    # ------------------------------------------------------------------ reactions

    def _react(self, dt: float, area) -> bool:
        food = self.world.claim_food(self)
        if food is not None:
            if self.state == "sleep":
                self.emit("mark", text="!", size=12)
            return self._go_eat(food, dt)

        if self.state == "sleep" or self.energy < 0.12:
            return False

        laser = self.world.laser_point()
        if laser is not None:
            return self._hunt_point(laser[0], laser[1], dt, area)

        toy = self.world.nearest_toy(self)
        if toy is not None and self.interest > 0.25:
            if toy.held:
                return self._hunt_point(toy.x, toy.y, dt, area)
            return self._play_with(toy, dt, area)
        return False

    def _move_towards(self, tx: float, speed: float, dt: float, area) -> bool:
        """Walk/run towards tx; returns True when arrived."""
        dx = tx - self.x
        self.facing = _sign(dx)
        step = speed * self.s * dt
        if abs(dx) <= step:
            self.x = tx
            return True
        self.x += step * self.facing
        self.phase += dt * (16.0 if speed > 100 else 7.5)
        lo, hi = area.left + 30 * self.s, area.right - 30 * self.s
        if self.x <= lo or self.x >= hi:
            self.x = min(max(self.x, lo), hi)
            return True
        return False

    def _go_eat(self, food, dt: float) -> bool:
        s = self.s
        side = -1 if food.x < self.x else 1  # approach from the side we're on
        spot = food.x - side * 30 * s
        if abs(self.x - spot) < 4 * s or abs(food.x - self.x) < 32 * s:
            self.facing = _sign(food.x - self.x)
            self.food = food
            food.claimed_by = self
            self.set_state("eat", 3.2)
            return True
        far = abs(spot - self.x) > 120 * s
        self.state = "run" if far else "walk"
        self._move_towards(spot, RUN_SPEED if far else WALK_SPEED * 1.6, dt, self.world.area_at(self.x, self.y - 4))
        return True

    def _hunt_point(self, px: float, py: float, dt: float, area) -> bool:
        """Chase something the cat can't touch with its paws: laser dot, a dangled toy."""
        s = self.s
        dx = px - self.x
        height = area.floor - py
        self.facing = _sign(dx) if abs(dx) > 4 * s else self.facing
        self.look_x = 1.0
        self.look_y = max(-1.0, min(1.0, -height / (150 * s) + 0.3))
        if self.jump_cd <= 0 and height < 45 * s and 28 * s < abs(dx) < 120 * s:
            self.pounce_target = (px, py)
            self.set_state("crouch", random.uniform(0.35, 0.75))
            return True
        if self.jump_cd <= 0 and 60 * s < height < 420 * s and abs(dx) < 50 * s:
            vy = -math.sqrt(2 * GRAVITY * s * (height + 10 * s))
            self._jump(dx * 2.0, max(vy, -1500 * s))
            return True
        if abs(dx) > 14 * s:
            fast = abs(dx) > 90 * s
            self.state = "chase" if fast else "walk"
            self._move_towards(px, RUN_SPEED * 1.15 if fast else WALK_SPEED * 1.6, dt, area)
        else:
            if self.state != "watch":
                self.set_state("watch", 1.0)
        return True

    def _play_with(self, toy, dt: float, area) -> bool:
        s = self.s
        dx = toy.x - self.x
        gap = area.floor - (toy.y + toy.radius)  # how high the toy is off the ground
        reach = 30 * s + toy.radius
        if abs(dx) < reach and gap < 30 * s:
            self.facing = _sign(dx)
            if self.bat_cd <= 0:
                self.set_state("bat", 0.32)
                self.bat_cd = 0.55
                toy.kick(self.facing * random.uniform(260, 700) * s, -random.uniform(120, 560) * s)
                self.interest -= random.uniform(0.06, 0.14)
                if random.random() < 0.15:
                    self.say(random.choice(EDITION.playful), 1.2)
            elif self.state not in ("stand", "watch"):
                self.set_state("watch", 0.6)
            return True
        if self.jump_cd <= 0 and 50 * s < gap < 300 * s and abs(dx) < 70 * s and toy.vy > -200 * s:
            vy = -math.sqrt(2 * GRAVITY * s * (gap + 20 * s))
            self._jump(dx * 2.2, max(vy, -1400 * s))
            return True
        if toy.moving() or abs(dx) > reach:
            fast = abs(dx) > 100 * s or toy.moving()
            self.state = "chase" if fast else "walk"
            self._move_towards(toy.x - _sign(dx) * reach * 0.6, RUN_SPEED if fast else WALK_SPEED * 1.4, dt, area)
            return True
        return False

    # ------------------------------------------------------------------ states

    def _choose_next(self, area):
        s = self.s
        e = self.energy
        if e < 0.2:
            self.set_state("lie", random.uniform(2.0, 5.0))
            return
        options = [
            ("walk", 3.0),
            ("sit", 2.0),
            ("stand", 1.0),
            ("groom", 0.8),
            ("lie", 0.5 + (1.0 - e) * 2.5),
            ("run", 1.3 * e if e > 0.55 else 0.0),
            ("meow", 0.45),
            ("hop", 0.4 * e if e > 0.5 else 0.0),
            ("stretch", 0.3),
        ]
        total = sum(w for _, w in options)
        r = random.uniform(0, total)
        for choice, w in options:
            r -= w
            if r <= 0:
                break
        lo, hi = area.left + 60 * s, area.right - 60 * s
        if choice == "walk":
            dist = random.uniform(80, 420) * s * random.choice((-1, 1))
            self.target_x = min(max(self.x + dist, lo), hi)
            self.set_state("walk", 30)
        elif choice == "run":
            self.target_x = random.uniform(lo, hi)
            if abs(self.target_x - self.x) < 200 * s:
                self.target_x = lo if self.x > (lo + hi) / 2 else hi
            self.set_state("run", 30)
        elif choice == "sit":
            self.set_state("sit", random.uniform(3.0, 9.0))
        elif choice == "stand":
            self.set_state("stand", random.uniform(1.0, 3.0))
        elif choice == "groom":
            self.set_state("groom", random.uniform(2.5, 5.0))
        elif choice == "lie":
            self.set_state("lie", random.uniform(4.0, 10.0))
        elif choice == "meow":
            self.say(random.choice(MEOWS))
            self.set_state("stand", 1.6)
        elif choice == "hop":
            self._jump(self.facing * 160 * s, -560 * s)
        else:
            self.set_state("stretch", 1.6)

    def _st_stand(self, dt, area):
        if self._done():
            self._choose_next(area)

    def _st_walk(self, dt, area):
        if self._move_towards(self.target_x, WALK_SPEED, dt, area) or self._done():
            self._choose_next(area)

    def _st_run(self, dt, area):
        if self._move_towards(self.target_x, RUN_SPEED, dt, area) or self._done():
            self.energy -= 0.04
            self.set_state(random.choice(("sit", "stand", "lie")), random.uniform(2.0, 5.0))

    def _st_chase(self, dt, area):  # target vanished
        self.set_state("stand", random.uniform(0.6, 1.5))

    def _st_watch(self, dt, area):
        if self._done():
            self.set_state("sit", random.uniform(1.5, 4.0))

    def _st_sit(self, dt, area):
        if self._done():
            if random.random() < 0.3:
                self.set_state("groom", random.uniform(2.5, 5.0))
            else:
                self._choose_next(area)

    def _st_groom(self, dt, area):
        if self._done():
            self.set_state("sit", random.uniform(2.0, 4.0))

    def _st_lie(self, dt, area):
        if self._done():
            if self.energy < 0.6 or random.random() < 0.35:
                self.set_state("sleep", random.uniform(18.0, 45.0))
            else:
                self.set_state("stretch", 1.6)

    def _st_sleep(self, dt, area):
        if (self.state_time > 12.0 and self.energy >= 1.0) or self._done():
            self.set_state("stretch", 1.6)
            if random.random() < 0.5:
                self.say("*yawn*", 1.6)

    def _st_stretch(self, dt, area):
        if self._done():
            self.set_state("stand", random.uniform(0.5, 1.5))

    def _st_land(self, dt, area):
        if self._done():
            self.set_state("stand", random.uniform(0.3, 1.2))

    def _st_bat(self, dt, area):
        if self._done():
            self.set_state("watch", random.uniform(0.2, 0.6))

    def _st_crouch(self, dt, area):
        if not self._done():
            return
        tx, ty = self.pounce_target or (self.x + self.facing * 60 * self.s, area.floor)
        s = self.s
        height = max(30 * s, area.floor - ty + 25 * s)
        vy = -math.sqrt(2 * GRAVITY * s * height)
        vy = max(vy, -1400 * s)
        flight = 2 * abs(vy) / (GRAVITY * s)
        vx = (tx - self.x) / flight
        vx = max(-950 * s, min(950 * s, vx))
        self._jump(vx, vy)

    def _st_eat(self, dt, area):
        food = self.food
        if food is None or food not in self.world.foods or food.held or not food.on_ground:
            self.food = None
            self.set_state("stand", 0.5)
            if food is not None and food.held:
                self.say("Hey!", 1.2)
            return
        food.bites = min(3, int(self.state_time / self.state_dur * 4))
        if self._done():
            self.world.remove_food(food)
            self.food = None
            self.energy = min(1.0, self.energy + 0.35)
            self.happy = 2.0
            self.emit("heart", 2)
            self.say(random.choice(("Yum!", "Nom nom", "Purr~")), 1.6)
            self.set_state("groom", random.uniform(3.0, 5.0))

    def _st_air(self, dt, area):  # landed outside _physics (shouldn't really happen)
        self.set_state("stand", 0.5)

    def _st_held(self, dt, area):
        self.set_state("stand", 0.5)

    # ------------------------------------------------------------------ interaction

    def pet(self):
        if self.state == "sleep":
            self.emit("heart", 1)
            self.say("purr…", 1.4)
            return
        self.annoy += 1.0
        if self.annoy > 4.5:
            self.annoy = 2.5
            self.happy = 0.0
            self.say(EDITION.upset, 1.4)
            area = self.world.area_at(self.x, self.y - 4)
            self.target_x = self.x - self.facing * 250 * self.s
            self.target_x = min(max(self.target_x, area.left + 60 * self.s), area.right - 60 * self.s)
            self.set_state("run", 5)
            return
        self.happy = 1.8
        self.emit("heart", 2)
        if random.random() < 0.5:
            self.say(random.choice(HAPPY), 1.4)
        if self.on_ground and self.state in ("walk", "run", "stand", "chase"):
            self.set_state("sit", random.uniform(2.0, 4.0))

    def meow(self):
        self.say(random.choice(MEOWS))
        if self.on_ground and self.state not in ("sleep", "eat"):
            self._jump(self.facing * 60 * self.s, -480 * self.s)

    def wake(self):
        if self.state in ("sleep", "lie"):
            self.set_state("stretch", 1.6)

    def nap(self):
        if self.on_ground and not self.held:
            self.set_state("lie", 1.0)
            self.energy = min(self.energy, 0.3)

    def set_coat(self, coat: str):
        self.coat = coat
        self.palette = get_palette(coat)

    def rename(self, name: str):
        self.name = name
        if self.window is not None:
            self.window.setToolTip(name)

    def grab(self, gx: float, gy: float):
        if not self.held:
            if self.state == "sleep":
                self.say(EDITION.surprised, 1.2)
            self.held = True
            self.held_time = 0.0
            self.on_ground = False
            self.food = None
            self.set_state("held")
        self.x = gx
        self.y = gy + GRAB_HEIGHT * self.s

    def throw(self, vx: float, vy: float):
        self.held = False
        limit = 2600 * self.s
        self.vx = max(-limit, min(limit, vx))
        self.vy = max(-limit, min(limit, vy))
        self.on_ground = False
        self.set_state("air")

    # mouse events from the window
    def on_press(self, event):
        from PySide6.QtCore import Qt

        if event.button() != Qt.MouseButton.LeftButton:
            return
        gp = event.globalPosition()
        self.drag.press(gp.x(), gp.y())

    def on_move(self, event):
        gp = event.globalPosition()
        self.drag.move(gp.x(), gp.y())
        if self.drag.dragging:
            self.grab(gp.x(), gp.y())
            self.sync_window()

    def on_release(self, event):
        from PySide6.QtCore import Qt

        if event.button() != Qt.MouseButton.LeftButton:
            return
        gp = event.globalPosition()
        was_drag, vx, vy = self.drag.release(gp.x(), gp.y())
        if was_drag:
            self.throw(vx, vy)
        else:
            self.pet()

    def on_double_click(self, event):
        self.meow()

    def on_context_menu(self, event):
        self.world.show_menu(self, event.globalPos())

    # ------------------------------------------------------------------ drawing

    def pose(self) -> Pose:
        kind = self.pose_kind()
        if kind in ("sleep", "groom", "eat"):
            eyes = "closed"
        elif kind == "held":
            eyes = "wide" if self.held_time < 0.5 else "annoyed"
        elif kind in ("air", "crouch") or self.state in ("chase", "watch"):
            eyes = "wide"
        elif self.happy > 0:
            eyes = "happy"
        elif self.annoy > 2.5:
            eyes = "annoyed"
        elif self.blink_left > 0 or (kind == "lie" and self.energy < 0.35):
            eyes = "closed"
        else:
            eyes = "open"
        mouth = ""
        if kind == "groom":
            mouth = "tongue"
        elif self.bubble is not None and self.bubble[1] > 1.0 and self.bubble[0] not in ("purr…", "♥"):
            mouth = "open"
        angle = 0.0
        if kind == "air":
            angle = max(-35.0, min(35.0, self.vy / self.s * 0.03))
        wiggle = math.sin(self.t * 28) * 2.5 if kind == "crouch" and self.state == "crouch" else 0.0
        swipe = min(1.0, self.state_time / 0.25) if kind == "bat" else 0.0
        return Pose(
            kind=kind,
            phase=self.phase,
            tail=math.sin(self.tail_t),
            t=self.t,
            eyes=eyes,
            look_x=self.look_x,
            look_y=self.look_y,
            angle=angle,
            ears_back=kind in ("run", "held") or self.annoy > 2.5,
            mouth=mouth,
            blush=self.happy > 0,
            wiggle=wiggle,
            swipe=swipe,
        )

    def window_rect(self) -> tuple[int, int, int, int]:
        s = self.s
        w, h = int(CAT_W * s), int(CAT_H * s)
        return int(round(self.x - w / 2)), int(round(self.y - (CAT_H - FOOT) * s)), w, h

    def _mask_rects(self, kind: str):
        s = self.s
        ox, oy = CAT_W / 2, CAT_H - FOOT
        x0, y0, x1, y1 = POSE_BOUNDS.get(kind, POSE_BOUNDS["stand"])
        if self.palette.mane is not None:  # the mane sticks out past a cat's head
            x0, y0, x1 = x0 - 6, y0 - 10, x1 + 10
        if self.facing < 0:
            x0, x1 = -x1, -x0
        rects = [((ox + x0) * s, (oy + y0) * s, (x1 - x0) * s, (y1 - y0) * s)]
        if self.effects or self.bubble:
            hx, hy = self._head()
            rects.append(((ox + hx - 45) * s, (oy + hy - 75) * s, 90 * s, 70 * s))
        return [tuple(int(v) for v in r) for r in rects]

    def sync_window(self):
        if self.window is None:
            return
        self.window.place(*self.window_rect())
        self.window.apply_mask(self._mask_rects(self.pose_kind()))
        self.window.update()

    def paint(self, p):
        s = self.s
        p.translate(CAT_W / 2 * s, (CAT_H - FOOT) * s)
        p.scale(s, s)
        p.save()
        if self.facing < 0:
            p.scale(-1, 1)
        draw_cat(p, self.palette, self.pose())
        p.restore()
        for e in self.effects:
            alpha = 1.0 - (e["life"] / e["max"]) ** 2
            draw_effect(p, e["kind"], e["x"], e["y"], alpha, e["size"], e["text"])
        if self.bubble is not None:
            text, left = self.bubble
            hx, hy = self._head()
            bx = max(-CAT_W / 2 + bubble_rect(0, 0, text).width() / 2 + 2, min(CAT_W / 2 - 30, hx))
            draw_bubble(p, bx, hy - 18, text, min(1.0, left * 3))

    def close(self):
        if self.window is not None:
            self.window.hide()
            self.window.deleteLater()
            self.window = None

    # unused but handy for debugging
    def bounds(self) -> QRectF:
        x, y, w, h = self.window_rect()
        return QRectF(x, y, w, h)
