import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from desktop_cat.cat import Cat
from desktop_cat.palettes import LION_PALETTES, PALETTES
from desktop_cat.playground import Playground
from desktop_cat.render import POSE_BOUNDS, Pose, draw_cat, make_icon_image
from desktop_cat.settings import Settings
from desktop_cat.toys import Fish, YarnBall

SCREEN = QRect(0, 0, 1920, 1040)  # floor at y = 1040


@pytest.fixture(scope="session", autouse=True)
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pg(tmp_path):
    random.seed(1)
    world = Playground(Settings(path=str(tmp_path / "s.json"), scale=1.0), headless=True)
    world.set_areas([SCREEN])
    return world


def run(pg, seconds, dt=1 / 60):
    for _ in range(int(seconds / dt)):
        pg.step(dt)


def test_dropped_cat_lands_on_floor(pg):
    cat = pg.add_cat("orange")
    assert not cat.on_ground
    run(pg, 2)
    assert cat.on_ground
    assert cat.y == pytest.approx(1040)


def test_cat_stays_on_screen_for_a_long_time(pg):
    cats = [pg.add_cat(k) for k in PALETTES]
    pg.toss_yarn()
    run(pg, 120, dt=1 / 30)
    for cat in cats:
        assert 0 <= cat.x <= 1920
        assert cat.y <= 1040 + 0.001
        assert 0.0 <= cat.energy <= 1.0


def test_thrown_cat_bounces_off_walls_and_lands(pg):
    cat = pg.add_cat("black")
    run(pg, 2)
    cat.grab(500, 400)
    assert cat.held and cat.pose_kind() == "held"
    cat.throw(-5000, -800)
    run(pg, 3)
    assert cat.on_ground and not cat.held
    assert cat.x >= 0


def test_cat_goes_and_eats_fish(pg):
    cat = pg.add_cat("grey")
    run(pg, 2)
    cat.energy = 0.5
    pg.drop_fish(near=cat)
    fish = pg.foods[0]
    ate = False
    for _ in range(60 * 15):
        pg.step(1 / 60)
        if fish not in pg.foods:
            ate = True
            break
    assert ate
    assert cat.energy > 0.5


def test_sleeping_cat_recovers_energy(pg):
    cat = pg.add_cat("white")
    run(pg, 2)
    cat.energy = 0.1
    cat.set_state("sleep", 60)
    run(pg, 10)
    assert cat.energy > 0.3


def test_cat_plays_with_yarn(pg):
    cat = pg.add_cat("calico")
    run(pg, 2)
    cat.energy = 1.0
    ball = YarnBall(pg, cat.x + 300, 1040 - 12, 0, 0)
    pg.toys.append(ball)
    hit = False
    for _ in range(60 * 10):
        pg.step(1 / 60)
        if abs(ball.vx) > 100:
            hit = True
            break
    assert hit, "cat never batted the ball"


def test_laser_makes_cat_chase(pg, monkeypatch):
    cat = pg.add_cat("siamese")
    run(pg, 2)
    cat.energy = 1.0
    target = (cat.x + 600, 1030)
    monkeypatch.setattr(pg, "laser_point", lambda: target)
    start = abs(target[0] - cat.x)
    run(pg, 2.5)
    assert abs(target[0] - cat.x) < start - 200


def test_petting_too_much_annoys(pg):
    cat = pg.add_cat("tuxedo")
    run(pg, 2)
    cat.set_state("stand", 10)
    for _ in range(8):
        cat.pet()
    assert cat.state == "run"


def test_fish_falls_and_rests(pg):
    fish = Fish(pg, 300, 50)
    pg.foods.append(fish)
    run(pg, 3)
    assert fish.on_ground
    assert fish.y == pytest.approx(1040 - fish.radius)


def test_settings_roundtrip(tmp_path):
    s = Settings(path=str(tmp_path / "x" / "settings.json"), scale=1.6, cats=[{"coat": "black", "name": "Nyx"}])
    s.save()
    loaded = Settings.load(tmp_path / "x" / "settings.json")
    assert loaded.scale == 1.6
    assert loaded.cats == [{"coat": "black", "name": "Nyx"}]


def test_bad_settings_file_falls_back(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json")
    s = Settings.load(path)
    assert s.cats == [] and s.scale > 0


@pytest.mark.parametrize("coat", list(PALETTES))
def test_every_pose_renders(coat):
    img = QImage(200, 160, QImage.Format.Format_ARGB32)
    for kind in POSE_BOUNDS:
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.translate(100, 150)
        draw_cat(p, PALETTES[coat], Pose(kind=kind, phase=1.0, tail=0.5, angle=20))
        p.end()
        # something got drawn
        assert any(img.pixelColor(x, y).alpha() > 0 for x in range(0, 200, 4) for y in range(0, 160, 4)), kind


def test_icon_renders():
    img = make_icon_image(64)
    assert img.width() == 64 and img.pixelColor(32, 36).alpha() == 255


def test_cat_rendering_through_paint(pg):
    cat = pg.add_cat("orange")
    cat.say("Meow!")
    cat.emit("heart", 2)
    x, y, w, h = cat.window_rect()
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    cat.paint(p)
    p.end()
    rects = cat._mask_rects(cat.pose_kind())
    assert rects and all(r[2] > 0 and r[3] > 0 for r in rects)
    assert isinstance(cat, Cat)


# ---------------------------------------------------------------- lion edition


@pytest.mark.parametrize("coat", list(LION_PALETTES))
def test_every_lion_pose_renders(coat):
    pal = LION_PALETTES[coat]
    img = QImage(220, 180, QImage.Format.Format_ARGB32)
    for kind in POSE_BOUNDS:
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.translate(110, 170)
        draw_cat(p, pal, Pose(kind=kind, phase=1.0, tail=0.5, angle=20, t=2.0))
        p.end()
        assert any(img.pixelColor(x, y).alpha() > 0 for x in range(0, 220, 4) for y in range(0, 180, 4)), kind
    icon = make_icon_image(64, pal)
    assert icon.pixelColor(32, 34).alpha() == 255


LION_SCRIPT = r"""
import os, random, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication, QMenu
app = QApplication([])
from desktop_cat.edition import EDITION
from desktop_cat.menu import fill_menu
from desktop_cat.palettes import LION_PALETTES, PALETTES
from desktop_cat.playground import Playground
from desktop_cat.settings import APP_NAME, Settings, config_dir
assert EDITION.key == "lion" and APP_NAME == "Desktop Lion", APP_NAME
assert config_dir().name in ("DesktopLion", "desktop-lion"), config_dir()
assert set(PALETTES) == {"lion", "lioness", "white_lion", "black_mane", "red_mane"}
random.seed(3)
pg = Playground(Settings(path=sys.argv[1], scale=1.0), headless=True)
pg.set_areas([QRect(0, 0, 1920, 1040)])
leo = pg.add_cat("lion", "Leo")
pg.add_cat(None)
for _ in range(600):
    pg.step(1 / 60)
assert all(c.coat in PALETTES for c in pg.cats)
leo.meow()
assert leo.bubble[0] in EDITION.calls
menu = QMenu()
fill_menu(menu, pg, leo)
texts = [a.text() for a in menu.actions()] + [m.title() for m in menu.findChildren(QMenu)]
assert "Leo the lion" in texts and "Add a lion" in texts and "Lion size" in texts, texts
pg.save()
print("lion ok")
"""


def test_lion_edition_end_to_end(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    env = dict(os.environ, DESKTOP_PET_EDITION="lion", PYTHONPATH=str(Path(__file__).resolve().parent.parent))
    out = subprocess.run(
        [sys.executable, "-c", LION_SCRIPT, str(tmp_path / "s.json")],
        env=env, capture_output=True, text=True, timeout=120,
    )  # fmt: skip
    assert out.returncode == 0, out.stderr[-2000:]
    assert "lion ok" in out.stdout
