"""Record Desktop Cat on a real Windows desktop (meant for a GitHub Actions Windows runner).

It sets the screen to 1920x1080, puts a wallpaper and a couple of ordinary
windows on the desktop, starts screen recording with ffmpeg (gdigrab), runs
the real app and drives the real mouse through a scripted demo: petting,
double-click meow, the right-click and tray menus, yarn ball, fish, laser
pointer, picking up and throwing, naps and adding cats.

Outputs (in --out):
  windows-demo.mp4   the screen recording (H.264)
  timeline.jsonl     what happened when (cat positions, menus, pointer), for editing
  setup.png          a screenshot of the desktop before the cats arrive

    python promo/windows/record_demo.py --out out
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

user32 = ctypes.windll.user32

# ------------------------------------------------------------------ display


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG),
        ("dmPositionY", wintypes.LONG),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


def set_resolution(want_w=1920, want_h=1080):
    modes = set()
    i = 0
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    while user32.EnumDisplaySettingsW(None, i, ctypes.byref(dm)):
        modes.add((dm.dmPelsWidth, dm.dmPelsHeight))
        i += 1
    print("display modes:", sorted(modes))
    fits = [m for m in modes if m[0] <= want_w and m[1] <= want_h]
    if not fits:
        return
    target = (want_w, want_h) if (want_w, want_h) in modes else max(fits, key=lambda m: m[0] * m[1])
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(DEVMODEW)
    user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm))  # ENUM_CURRENT_SETTINGS
    print("current:", dm.dmPelsWidth, dm.dmPelsHeight)
    dm.dmPelsWidth, dm.dmPelsHeight = target
    dm.dmFields = 0x80000 | 0x100000
    rc = user32.ChangeDisplaySettingsW(ctypes.byref(dm), 0)
    print("set resolution", target, "->", rc)
    time.sleep(2)


def set_wallpaper(path: Path):
    ok = user32.SystemParametersInfoW(20, 0, str(path), 3)
    print("wallpaper:", ok)


def find_window(predicate, timeout=8.0):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if predicate(buf.value, cls.value):
            found.append(hwnd)
        return True

    end = time.time() + timeout
    while time.time() < end:
        found.clear()
        user32.EnumWindows(cb, 0)
        if found:
            return found[0]
        time.sleep(0.3)
    return None


def minimize_consoles():
    """Tuck away the runner's own console windows so the desktop looks lived-in, not CI."""
    classes = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow"}
    hits = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if user32.IsWindowVisible(hwnd) and cls.value in classes:
            hits.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    for hwnd in hits:
        user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
    print("minimized consoles:", len(hits))


def place(hwnd, x, y, w, h):
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.MoveWindow(hwnd, x, y, w, h, True)


# ------------------------------------------------------------------ mouse

LEFTDOWN, LEFTUP, RIGHTDOWN, RIGHTUP = 0x2, 0x4, 0x8, 0x10


def cursor():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def set_cursor(x, y):
    user32.SetCursorPos(int(round(x)), int(round(y)))


def button(flag):
    user32.mouse_event(flag, 0, 0, 0, 0)


# ------------------------------------------------------------------ demo


def make_wallpaper(path: Path, w: int, h: int):
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient

    img = QImage(w, h, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#1b2a6b"))
    g.setColorAt(0.5, QColor("#3d5bd9"))
    g.setColorAt(1, QColor("#8fb8ff"))
    p.fillRect(QRectF(0, 0, w, h), g)
    rnd = random.Random(4)
    for _ in range(9):
        cx, cy, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(200, 620)
        rg = QRadialGradient(QPointF(cx, cy), r)
        c = QColor(rnd.choice(["#b9d3ff", "#ffffff", "#7aa2ff", "#c7b8ff"]))
        c.setAlpha(70)
        rg.setColorAt(0, c)
        c.setAlpha(0)
        rg.setColorAt(1, c)
        p.fillRect(QRectF(0, 0, w, h), rg)
    p.end()
    img.save(str(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--scale", type=float, default=2.1)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    set_resolution()
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    print("screen:", sw, sh)

    os.environ["APPDATA"] = str(out / "appdata")  # fresh settings
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication, QMenu, QWidget

    from desktop_cat.menu import Tray, app_icon, fill_menu
    from desktop_cat.playground import Playground
    from desktop_cat.settings import Settings

    app = QApplication(sys.argv)
    app.setApplicationName("Desktop Cat")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())

    # desktop dressing: wallpaper and a couple of ordinary windows
    wall = out / "wallpaper.png"
    make_wallpaper(wall, sw, sh)
    set_wallpaper(wall)
    doc = Path(os.environ.get("USERPROFILE", str(out))) / "Documents"
    doc.mkdir(parents=True, exist_ok=True)
    notes = doc / "todo.txt"
    notes.write_text(
        "TODO\r\n\r\n- finish the quarterly report\r\n- reply to emails\r\n- review pull requests\r\n"
        "- take a break and pet the cat\r\n",
        encoding="utf-8",
    )
    for cmd in (["notepad.exe", str(notes)], ["explorer.exe", str(doc)]):
        try:
            subprocess.Popen(cmd)
        except OSError as exc:
            print("could not start", cmd[0], exc)
    np_hwnd = find_window(lambda t, c: "todo" in t.lower())
    ex_hwnd = find_window(lambda t, c: c == "CabinetWClass")
    place(np_hwnd, int(sw * 0.07), int(sh * 0.09), int(sw * 0.4), int(sh * 0.5))
    place(ex_hwnd, int(sw * 0.5), int(sh * 0.14), int(sw * 0.43), int(sh * 0.55))
    minimize_consoles()
    time.sleep(1.5)
    QGuiApplication.primaryScreen().grabWindow(0).save(str(out / "setup.png"))

    settings = Settings(path=str(out / "settings.json"), scale=args.scale)
    pg = Playground(settings)
    pg.menu_builder = lambda cat, toy: fill_menu(QMenu(), pg, cat, toy)
    tray = Tray(pg)
    pg.start()
    app.aboutToQuit.connect(pg.shutdown)

    area = pg.primary_area()

    # ---------------------------------------------------------------- recording
    raw = out / "raw.mp4"
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    if sys.platform == "win32":
        grab = ["-f", "gdigrab", "-framerate", "30", "-draw_mouse", "1", "-i", "desktop"]
    else:  # dry runs on Linux/X11
        grab = ["-f", "x11grab", "-framerate", "30", "-video_size", f"{sw}x{sh}", "-i", os.environ.get("DISPLAY", ":0")]
    rec = subprocess.Popen(
        [ffmpeg, "-y", "-loglevel", "error", *grab,
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", str(raw)],
        stdin=subprocess.PIPE,
    )  # fmt: skip
    t_start = time.monotonic()
    log = open(out / "timeline.jsonl", "w", encoding="utf-8")

    def now():
        return time.monotonic() - t_start

    def mark(event, **kw):
        log.write(json.dumps({"t": round(now(), 3), "event": event, **kw}) + "\n")
        log.flush()
        print(f"{now():6.2f}  {event} {kw if kw else ''}")

    # a white flash so the video and the log can be lined up exactly
    flash = QWidget(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
    flash.setStyleSheet("background: white;")
    flash.setGeometry(0, 0, sw, sh)

    def sample():
        popup = QApplication.activePopupWidget()
        pr = None
        if popup is not None and popup.isVisible():
            g = popup.frameGeometry()
            pr = [g.x(), g.y(), g.width(), g.height()]
        log.write(json.dumps({
            "t": round(now(), 3),
            "cursor": cursor(),
            "cats": [[round(c.x), round(c.y), c.state, c.coat] for c in pg.cats],
            "toys": [[round(t.x), round(t.y)] for t in pg.toys],
            "fish": [[round(f.x), round(f.y)] for f in pg.foods],
            "laser": pg.laser is not None,
            "popup": pr,
        }) + "\n")  # fmt: skip

    sampler = QTimer()
    sampler.timeout.connect(sample)
    sampler.start(100)

    # ---------------------------------------------------------------- helpers for the script

    def glide(x, y, dur=0.6):
        x0, y0 = cursor()
        steps = max(1, int(dur / 0.016))
        for i in range(1, steps + 1):
            k = i / steps
            k = k * k * (3 - 2 * k)
            set_cursor(x0 + (x - x0) * k, y0 + (y - y0) * k)
            yield 0.016

    def click(btn="left"):
        down, up = (LEFTDOWN, LEFTUP) if btn == "left" else (RIGHTDOWN, RIGHTUP)
        button(down)
        yield 0.07
        button(up)
        yield 0.05

    def popup():
        w = QApplication.activePopupWidget()
        return w if isinstance(w, QMenu) and w.isVisible() else None

    def action_pos(menu, text):
        for a in menu.actions():
            if a.text().replace("&", "").startswith(text):
                r = menu.actionGeometry(a)
                c = menu.mapToGlobal(r.center())
                return c.x(), c.y()
        return None

    def wait_popup(timeout=2.0):
        end = time.monotonic() + timeout
        while popup() is None and time.monotonic() < end:
            yield 0.05

    def tour(items, pause=0.32):
        """Hover over menu items one by one so viewers can read them."""
        for text in items:
            m = popup()
            if m is None:
                return
            pos = action_pos(m, text)
            if pos is None:
                # we may be inside a submenu; look at its parent
                parent = m.parentWidget()
                if isinstance(parent, QMenu):
                    pos = action_pos(parent, text)
            if pos is None:
                continue
            yield from glide(pos[0] - 30, pos[1], 0.18)
            yield pause

    def choose(text, dur=0.35):
        """Click an item in the open menu (or its open submenu)."""
        for _ in range(20):
            m = popup()
            if m is not None and action_pos(m, text):
                x, y = action_pos(m, text)
                yield from glide(x - 30, y, dur)
                yield 0.25
                mark("choose", item=text)
                yield from click()
                return
            yield 0.05
        mark("choose-missing", item=text)
        # close whatever is open
        for _ in range(3):
            m = popup()
            if m is None:
                break
            m.close()
            yield 0.05

    def open_submenu(text):
        m = popup()
        if m is None:
            return
        pos = action_pos(m, text)
        if pos is None:
            return
        yield from glide(pos[0] - 30, pos[1], 0.3)
        yield 0.6
        # move sideways into the submenu
        sub = popup()
        if sub is not None and sub is not m:
            g = sub.geometry()
            yield from glide(g.left() + 40, pos[1], 0.25)

    def cat_point(cat, dy=30):
        return cat.x - cat.facing * 4 * args.scale, cat.y - dy * args.scale

    def chase_cat(cat, dur=0.55):
        """Glide to a cat, following it if it moves."""
        x0, y0 = cursor()
        steps = max(1, int(dur / 0.016))
        for i in range(1, steps + 1):
            k = i / steps
            k = k * k * (3 - 2 * k)
            x, y = cat_point(cat)
            set_cursor(x0 + (x - x0) * k, y0 + (y - y0) * k)
            yield 0.016

    def open_cat_menu(cat):
        for attempt in range(4):
            yield from chase_cat(cat, 0.55 if attempt == 0 else 0.2)
            set_cursor(*cat_point(cat))
            mark("cat-menu", coat=cat.coat)
            yield from click("right")
            yield from wait_popup(0.8)
            if popup() is not None:
                yield 0.5
                return
        mark("cat-menu-failed")

    tray_ok = {"v": None}

    def open_tray_menu():
        g = tray.icon.geometry()
        if g.isValid() and g.width() > 0 and 0 <= g.center().x() <= sw and g.center().y() > sh * 0.7:
            yield from glide(g.center().x(), g.center().y(), 0.7)
            yield 0.25
            mark("tray-menu", rect=[g.x(), g.y(), g.width(), g.height()])
            yield from click("right")
            yield from wait_popup()
            if popup() is not None:
                yield 0.4
                return
        # no usable tray icon: the same menu lives on every cat
        mark("tray-fallback")
        yield from open_cat_menu(pg.cats[0])

    # ---------------------------------------------------------------- the script

    def script():
        set_cursor(sw * 0.62, sh * 0.42)
        yield 0.8
        flash.show()
        flash.raise_()
        mark("flash-on")
        yield 0.2
        flash.hide()
        mark("flash-off")
        yield 1.0

        mark("scene", name="arrive")
        mochi = pg.add_cat("orange", "Mochi")
        mochi.x = area.left + (area.right - area.left) * 0.42
        yield 2.4
        mochi.target_x = mochi.x + 260
        mochi.set_state("walk", 30)
        yield 2.6

        mark("scene", name="pet")
        yield from chase_cat(mochi, 0.8)
        for _ in range(3):
            x, y = cat_point(mochi)
            set_cursor(x, y)
            yield from click()
            yield 0.45
        yield 0.6
        mark("scene", name="meow")
        x, y = cat_point(mochi)
        set_cursor(x, y)
        button(LEFTDOWN); yield 0.04; button(LEFTUP); yield 0.07  # noqa: E702
        button(LEFTDOWN); yield 0.04; button(LEFTUP)  # noqa: E702
        yield 1.6

        mark("scene", name="cat-menu")
        yield from open_cat_menu(mochi)
        yield from tour(["Pet", "Give a fish", "Nap time", "Change coat"], 0.4)
        yield from open_submenu("Change coat")
        yield 0.9
        yield from tour(["Rename", "Send home", "Add a cat"], 0.35)
        yield from open_submenu("Add a cat")
        yield 0.6
        yield from choose("Calico")
        yield 2.4

        mark("scene", name="tray-menu")
        yield from open_tray_menu()
        yield from tour(["Add a cat", "Toss a yarn ball", "Drop a fish", "Laser pointer", "Clear toys", "Cat size"], 0.38)
        yield from open_submenu("Cat size")
        yield 0.9
        yield from tour(["Hide cats", "Start at login", "About", "Quit"], 0.32)
        yield from choose("Toss a yarn ball")
        mark("scene", name="yarn")
        yield from glide(sw * 0.5, sh * 0.45, 1.0)
        yield 4.0
        if pg.toys:
            ball = pg.toys[0]
            yield from glide(ball.x, ball.y, 0.5)
            ball = pg.toys[0]
            set_cursor(ball.x, ball.y)
            mark("grab-ball")
            button(LEFTDOWN)
            yield 0.05
            x0, y0 = ball.x, ball.y
            for i in range(1, 36):
                k = i / 35
                set_cursor(x0 + (sw * 0.5 - x0) * k, y0 + (sh * 0.35 - y0) * k)
                yield 0.016
            for i in range(1, 6):
                set_cursor(sw * 0.5 + i * 45, sh * 0.35 - i * 14)
                yield 0.016
            button(LEFTUP)
            mark("throw-ball")
        yield 5.0

        mark("scene", name="fish")
        yield from open_tray_menu()
        yield from choose("Drop a fish", 0.5)
        yield 0.8
        yield from open_tray_menu()
        yield from choose("Drop a fish", 0.3)
        yield from glide(sw * 0.55, sh * 0.5, 0.8)
        yield 4.6

        mark("scene", name="laser")
        yield from open_tray_menu()
        yield from choose("Laser pointer")
        cx = (area.left + area.right) / 2
        span = (area.right - area.left) * 0.36
        floor = area.floor
        t0 = time.monotonic()
        while time.monotonic() - t0 < 8.5:
            t = time.monotonic() - t0
            hop = max(0.0, math.sin(t * 2.3 - 0.8)) ** 4
            set_cursor(cx + span * math.sin(t * 1.25), floor - 22 - 260 * hop)
            yield 0.016
        yield from open_tray_menu()
        yield from choose("Laser pointer")
        yield 0.8

        mark("scene", name="throw")
        hero = min(pg.cats, key=lambda c: abs(c.x - (area.left + area.right) / 2))
        yield from chase_cat(hero, 0.7)
        x, y = cat_point(hero)
        set_cursor(x, y)
        button(LEFTDOWN)
        mark("grab-cat", coat=hero.coat)
        yield 0.05
        sx, sy = x, y
        tx, ty = sx - 140, area.top + (area.floor - area.top) * 0.35
        for i in range(1, 60):
            k = i / 59
            k = k * k * (3 - 2 * k)
            set_cursor(sx + (tx - sx) * k, sy + (ty - sy) * k)
            yield 0.016
        for i in range(40):  # let it dangle a moment, swaying
            set_cursor(tx + math.sin(i / 6) * 18, ty)
            yield 0.016
        for i in range(1, 7):  # flick
            set_cursor(tx + i * 60, ty - i * 22)
            yield 0.016
        button(LEFTUP)
        mark("throw-cat")
        yield from glide(sw * 0.6, sh * 0.35, 0.6)
        yield 3.0

        mark("scene", name="nap")
        sleeper = pg.cats[-1]
        yield from open_cat_menu(sleeper)
        yield from choose("Nap time")
        mochi.set_state("groom", 6)
        yield from glide(sw * 0.62, sh * 0.4, 0.6)
        yield 5.0

        mark("scene", name="more-cats")
        for _ in range(2):
            yield from open_tray_menu()
            yield from open_submenu("Add a cat")
            yield 0.3
            yield from choose("Surprise me")
            yield 0.6
        yield from glide(sw * 0.62, sh * 0.4, 0.6)
        yield 5.0
        mark("end")

    gen = script()

    def step():
        try:
            wait = next(gen)
        except StopIteration:
            finish()
            return
        QTimer.singleShot(max(0, int(wait * 1000)), step)

    def finish():
        sampler.stop()
        log.close()
        try:
            rec.stdin.write(b"q")
            rec.stdin.flush()
            rec.wait(timeout=30)
        except Exception as exc:  # noqa: BLE001
            print("stopping ffmpeg:", exc)
            rec.kill()
        app.quit()

    QTimer.singleShot(1500, step)
    # hard stop in case the script gets stuck somewhere
    QTimer.singleShot(150_000, finish)
    app.exec()

    # smaller, well-compressed copy for the repository
    final = out / "windows-demo.mp4"
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libx264", "-preset", "slow", "-crf", "19",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)],
        check=True,
    )  # fmt: skip
    raw.unlink()
    print("done:", final, final.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
