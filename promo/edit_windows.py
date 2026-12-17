"""Cut the real Windows screen recording into the promo video.

Input: promo/raw/<runner>/windows-demo.mp4 and timeline.jsonl, made by
promo/windows/record_demo.py on a GitHub Actions Windows runner.

The edit follows the timeline: each scene is a stretch of the recording with
a caption, and a virtual camera that zooms and pans to keep the cats (or the
open menu) in frame.  The look (background, captions, footer, music) is shared
with promo/make_video.py.

    python promo/edit_windows.py --raw promo/raw/windows-2025            # 4:5
    python promo/edit_windows.py --raw promo/raw/windows-2025 --format 9x16
    python promo/edit_windows.py --raw ... --stills                        # a few PNGs
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "promo"))

import make_video as mv  # noqa: E402
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath, QPen  # noqa: E402

from desktop_cat.render import make_icon_image  # noqa: E402

FPS = 30
WATERMARK = (1726, 986, 1920, 1040)  # Windows "Test Mode / build" text on the runner, at 1920x1080
CARDS = {  # where the recording sits, per output format
    "4x5": QRectF(36, 330, 1008, 860),
    "9x16": QRectF(36, 650, 1008, 910),
}


# ----------------------------------------------------------------------------- source


def probe(path: Path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    s = json.loads(out)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return s["width"], s["height"], float(num) / float(den)


def find_flash(path: Path, limit=15.0) -> float:
    """Time (s) of the first almost-white frame: the sync flash."""
    w, h = 32, 18
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-t", str(limit), "-i", str(path), "-vf", f"scale={w}:{h},format=gray",
         "-f", "rawvideo", "-r", str(FPS), "-"],
        stdout=subprocess.PIPE,
    )  # fmt: skip
    i = 0
    while True:
        buf = proc.stdout.read(w * h)
        if len(buf) < w * h:
            break
        if sum(buf) / len(buf) > 225:
            proc.kill()
            return i / FPS
        i += 1
    return 0.0


class Timeline:
    def __init__(self, path: Path):
        self.samples = []
        self.events = []
        for line in path.read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            (self.events if "event" in d else self.samples).append(d)

    def first(self, event, after=0.0, **match):
        for e in self.events:
            if e["event"] == event and e["t"] >= after and all(e.get(k) == v for k, v in match.items()):
                return e["t"]
        return None

    def sample(self, t):
        best = None
        for s in self.samples:
            if s["t"] <= t:
                best = s
            else:
                break
        return best or (self.samples[0] if self.samples else None)


# ----------------------------------------------------------------------------- camera


def union(rects):
    rects = [r for r in rects if r is not None]
    if not rects:
        return None
    x0 = min(r[0] for r in rects)
    y0 = min(r[1] for r in rects)
    x1 = max(r[2] for r in rects)
    y1 = max(r[3] for r in rects)
    return [x0, y0, x1, y1]


def focus_rect(sample, mode, scale, sw, sh):
    if sample is None or mode == "wide":
        return [0, 0, sw, sh]
    cw, ch = 130 * scale, 120 * scale
    rects = []
    if mode in ("cats", "cats+cursor", "cats+popup", "all"):
        cats = sample["cats"]
        if mode != "all" and len(cats) > 1:
            # keep the shot tight: only the cats near the action (fish, toy or pointer)
            if sample["fish"]:
                ax = sample["fish"][0][0]
            elif sample["toys"] and mode == "cats":
                ax = sample["toys"][0][0]
            else:
                ax = (sample.get("cursor") or [sw / 2])[0]
            near = [c for c in cats if abs(c[0] - ax) < 520]
            cats = near or [min(cats, key=lambda c: abs(c[0] - ax))]
        for x, y, state, coat in cats:
            top = y - ch * (1.6 if state in ("held", "air") else 1.0)
            rects.append([x - cw * 0.75, top, x + cw * 0.75, sh])
        for x, y in sample["toys"] + sample["fish"]:
            rects.append([x - 60, y - 60, x + 60, sh])
    if mode in ("cats+cursor",) and sample.get("cursor"):
        x, y = sample["cursor"]
        rects.append([x - 70, y - 70, x + 70, y + 70])
    if mode in ("popup", "cats+popup") and sample.get("popup"):
        x, y, w, h = sample["popup"]
        rects.append([x - 30, y - 30, x + w + 30, y + h + 30])
        # submenus open next to the menu; leave room
        rects.append([x - 30, y - 30, x + w + 260, y + h + 30])
    if mode == "popup" and not sample.get("popup") and sample.get("cursor"):
        x, y = sample["cursor"]
        rects.append([x - 200, y - 200, x + 200, sh])
    return union(rects) or [0, 0, sw, sh]


def crop_for(rect, aspect, sw, sh, min_w):
    x0, y0, x1, y1 = rect
    w = max(x1 - x0, (y1 - y0) * aspect, min_w)
    h = w / aspect
    if h > sh:
        h = sh
        w = h * aspect
    if w > sw:
        w = sw
        h = w / aspect
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    x = min(max(cx - w / 2, 0), sw - w)
    y = min(max(cy - h / 2, 0), sh - h)
    return [x, y, w, h]


# ----------------------------------------------------------------------------- edit decision list


@dataclass
class Seg:
    start: float  # timeline (log) seconds
    end: float
    caption: mv.Caption
    mode: str = "cats"
    speed: float = 1.0
    zoom: float = 0.45  # min crop width as a fraction of the screen width
    sfx: list = field(default_factory=list)  # [(log time, kind)]


def build_edl(tl: Timeline) -> list[Seg]:
    t = tl.first
    C = mv.Caption
    arrive = t("scene", name="arrive")
    pet = t("scene", name="pet")
    meow = t("scene", name="meow")
    catmenu = t("scene", name="cat-menu")
    calico = t("choose", after=catmenu, item="Calico")
    tray = t("scene", name="tray-menu")
    yarn = t("choose", after=tray, item="Toss a yarn ball")
    throw_ball = t("throw-ball", after=yarn) or (yarn + 6)
    fish_scene = t("scene", name="fish")
    fish = t("choose", after=fish_scene, item="Drop a fish") or fish_scene
    laser_scene = t("scene", name="laser")
    laser = t("choose", after=laser_scene, item="Laser pointer") or laser_scene
    throw_scene = t("scene", name="throw")
    grab = t("grab-cat", after=throw_scene) or throw_scene
    thrown = t("throw-cat", after=grab) or grab + 2
    nap_scene = t("scene", name="nap")
    nap = t("choose", after=nap_scene, item="Nap time") or nap_scene
    more = t("scene", name="more-cats")
    end = t("end") or more + 8
    surprise = t("choose", after=more, item="Surprise me") or more + 2

    segs = [
        Seg(arrive + 0.1, arrive + 3.3, C(["Your Windows desktop", "needs a *cat.*"]), mode="cats", zoom=0.5),
        Seg(pet - 0.2, meow + 1.3, C(["Click to *pet*"], "Double-click and it meows"), mode="cats+cursor", zoom=0.34),
        Seg(catmenu + 0.4, calico + 0.15, C(["Right-click for *options*"], "Change coat, rename, feed, nap…"),
            mode="cats+popup", speed=1.35, zoom=0.4, sfx=[(calico, "click")]),
        Seg(calico + 0.15, calico + 2.3, C(["Adopt more *cats*"], "7 coats to choose from"), mode="cats", zoom=0.42),
        Seg(tray + 0.3, yarn + 0.1, C(["Lives in your *system tray*"], "Every option, one click away"),
            mode="popup", speed=1.45, zoom=0.4, sfx=[(yarn, "click")]),
        Seg(yarn + 0.1, min(throw_ball + 3.2, fish_scene), C(["Toss a *yarn ball*"], "It chases, bats and pounces"),
            mode="cats", speed=1.4, zoom=0.42, sfx=[(throw_ball, "whoosh")]),
        Seg(fish + 0.2, min(fish + 6.0, laser_scene), C(["Drop a *fish*"], "Snack time!"), mode="cats", speed=1.2,
            zoom=0.4, sfx=[(fish, "pop")]),
        Seg(laser + 0.4, laser + 7.0, C(["*Laser* pointer mode"], "Wave your mouse. Watch the chaos."),
            mode="cats+cursor", speed=1.1, zoom=0.42),
        Seg(grab - 0.6, thrown + 2.4, C(["Pick it up. *Throw it.*"], "It always lands on its feet"),
            mode="cats+cursor", zoom=0.42, sfx=[(grab, "click"), (thrown, "whoosh")]),
        Seg(nap + 0.3, nap + 4.0, C(["Naps & *grooming*"], "Just like a real cat"), mode="cats", zoom=0.4),
        Seg(surprise - 0.6, min(surprise + 4.5, end), C(["The more, the *merrier*"], "Up to 12 cats at once"),
            mode="all", speed=1.2, zoom=0.5, sfx=[(surprise, "click")]),
    ]
    return [s for s in segs if s.end > s.start + 0.3]


# ----------------------------------------------------------------------------- render


class Watermark:
    """Paint out the runner's "Test Mode / build" desktop text.

    A clean plate for the corner is estimated from the wallpaper around it on a
    frame where nothing covers it.  Later frames swap in the plate only where a
    pixel still matches the watermarked reference, so cats and menus passing
    over the corner stay untouched.
    """

    def __init__(self, ref: QImage | None):
        self.ok = ref is not None and (ref.width(), ref.height()) == (1920, 1080)
        if not self.ok:
            return
        import numpy as np

        self.np = np
        x0, y0, x1, y1 = WATERMARK
        a = self._arr(ref).astype(np.int16)
        self.ref = a[y0:y1, x0:x1].copy()
        top = a[y0 - 4, x0:x1]
        left = a[y0:y1, x0 - 4]
        self.clean = np.clip(top[None, :, :] + (left - a[y0 - 4, x0 - 4])[:, None, :], 0, 255).astype(np.uint8)

    @staticmethod
    def _arr(img: QImage):
        import numpy as np

        return np.frombuffer(img.bits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)[:, : img.width()]

    def __call__(self, frame: QImage) -> QImage:
        if not self.ok or (frame.width(), frame.height()) != (1920, 1080):
            return frame
        np = self.np
        x0, y0, x1, y1 = WATERMARK
        out = QImage(frame)
        b = self._arr(out)
        region = b[y0:y1, x0:x1]
        same = np.abs(region.astype(np.int16) - self.ref).max(axis=2) < 14
        # only where the whole neighbourhood still matches: a menu or cat over the
        # corner can match the white text pixel by pixel, but not around them
        k = 4
        pad = np.pad(same.astype(np.int32), k, mode="edge")
        c = pad.cumsum(0).cumsum(1)
        c = np.pad(c, ((1, 0), (1, 0)))
        n = 2 * k + 1
        frac = (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)
        keep = same & (frac > 0.97)
        # then grow into matching pixels right next to confident ones (text by an edge)
        for _ in range(3):
            pad = np.pad(keep.astype(np.int32), 1)
            near = sum(pad[1 + dy : pad.shape[0] - 1 + dy, 1 + dx : pad.shape[1] - 1 + dx]
                       for dy in (-1, 0, 1) for dx in (-1, 0, 1))  # fmt: skip
            keep = same & (near > 0)
        region[keep] = self.clean[keep]
        return out


def draw_card(p: QPainter, card: QRectF, frame: QImage, crop):
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(16):
        p.setBrush(QColor(40, 10, 70, 7))
        p.drawRoundedRect(card.adjusted(-i * 1.2, -i + 16, i * 1.2, i * 1.4 + 16), 30 + i, 30 + i)
    clip = QPainterPath()
    clip.addRoundedRect(card, 28, 28)
    p.setClipPath(clip)
    x, y, w, h = crop
    p.drawImage(card, frame, QRectF(x, y, w, h))
    p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 160), 2))
    p.drawRoundedRect(card.adjusted(1, 1, -1, -1), 27, 27)
    p.restore()


def draw_end(p: QPainter, local: float, card: QRectF):
    k = mv.ease_out(local / 0.5)
    p.save()
    p.setOpacity(k)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 18, 40, 150))
    clip = QPainterPath()
    clip.addRoundedRect(card, 28, 28)
    p.drawPath(clip)
    size = 150
    icon_r = QRectF(card.center().x() - size / 2, card.center().y() - 150 - (1 - k) * 30, size, size)
    p.drawImage(icon_r, mv.ICON)
    f = mv.font("Inter Display", 76, QFont.Weight.ExtraBold)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(card.left(), icon_r.bottom() + 10, card.width(), 90), Qt.AlignmentFlag.AlignCenter, "Desktop Cat")
    f2 = mv.font("Inter", 32, QFont.Weight.Medium)
    p.setFont(f2)
    p.setPen(QColor(255, 255, 255, 220))
    p.drawText(QRectF(card.left(), icon_r.bottom() + 100, card.width(), 50), Qt.AlignmentFlag.AlignCenter,
               "Free for Windows & Ubuntu")  # fmt: skip
    f3 = mv.font("Inter", 30, QFont.Weight.Bold)
    fm = QFontMetricsF(f3)
    w = fm.horizontalAdvance(mv.REPO) + 64
    pill = QRectF(card.center().x() - w / 2, icon_r.bottom() + 175, w, 62)
    p.setBrush(QColor("#f28c28"))
    p.drawRoundedRect(pill, 31, 31)
    p.setFont(f3)
    p.setPen(QColor("#ffffff"))
    p.drawText(pill, Qt.AlignmentFlag.AlignCenter, mv.REPO)
    p.restore()


def source_frames(path: Path, start: float, end: float, sw: int, sh: int):
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, start):.3f}", "-i", str(path), "-t", f"{end - start:.3f}",
         "-f", "rawvideo", "-pix_fmt", "bgra", "-r", str(FPS), "-"],
        stdout=subprocess.PIPE,
    )  # fmt: skip
    size = sw * sh * 4
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        yield QImage(buf, sw, sh, sw * 4, QImage.Format.Format_ARGB32).copy()
    proc.wait()


def render(raw_dir: Path, fmt: str, out: Path | None, stills: bool, scale: float):
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    QGuiApplication.setFont(mv.font("Inter", 12, QFont.Weight.DemiBold))
    mv.configure(fmt)
    mv.ICON = make_icon_image(128)
    card = CARDS[fmt]
    aspect = card.width() / card.height()

    video = raw_dir / "windows-demo.mp4"
    tl = Timeline(raw_dir / "timeline.jsonl")
    sw, sh, _ = probe(video)
    flash_log = tl.first("flash-on") or 0.0
    offset = find_flash(video) - flash_log  # video time = log time + offset
    print(f"source {sw}x{sh}, sync offset {offset:+.2f}s")

    ref = next(source_frames(video, 3.0 + offset, 3.2 + offset, sw, sh), None)
    unmark = Watermark(ref)

    segs = build_edl(tl)
    end_len = 3.6
    total = sum((s.end - s.start) / s.speed for s in segs) + end_len
    print(f"{len(segs)} scenes, {total:.1f}s")

    proc = None
    if out is not None:
        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{mv.W}x{mv.H}",
             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
             "-profile:v", "high", "-movflags", "+faststart", str(out)],
            stdin=subprocess.PIPE,
        )  # fmt: skip

    canvas = QImage(mv.W, mv.H, QImage.Format.Format_ARGB32)
    mv.events.clear()
    gt = 0.0
    cam = None
    last_frame = None
    last_crop = None
    still_at = {round(gt_) for gt_ in range(1, int(total), 4)}

    def compose(frame, crop, cap, local, length, end_card=False):
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        mv.draw_background(p, gt)
        if cap is not None:
            mv.draw_caption(p, cap, local, length)
        draw_card(p, card, frame, crop)
        if end_card:
            draw_end(p, local, card)
        mv.draw_footer(p)
        edge = min(gt / 0.3, (total - gt) / 0.5)
        if edge < 1:
            p.fillRect(QRectF(0, 0, mv.W, mv.H), QColor(255, 246, 234, int(255 * (1 - mv.clamp(edge)))))
        p.end()

    def emit(local_note=""):
        if proc is not None:
            proc.stdin.write(canvas.constBits().tobytes())
        elif stills and round(gt * FPS) % (FPS * 3) == 0:
            name = out_dir / f"still_{fmt}_{gt:05.1f}.png"
            canvas.save(str(name))
            print("wrote", name)

    out_dir = ROOT / "promo"
    for seg in segs:
        length = (seg.end - seg.start) / seg.speed
        n_out = int(round(length * FPS))
        for t_log, kind in seg.sfx:
            mv.events.append((gt + (t_log - seg.start) / seg.speed, kind))
        src = source_frames(video, seg.start + offset, seg.end + offset + 0.2, sw, sh)
        src_i = -1
        frame = None
        cam = None  # cut: new framing
        for i in range(n_out):
            want = int(i * seg.speed)
            while src_i < want:
                nxt = next(src, None)
                if nxt is None:
                    break
                frame = nxt
                src_i += 1
            if frame is None:
                break
            t_log = seg.start + i * seg.speed / FPS
            sample = tl.sample(t_log)
            target = crop_for(focus_rect(sample, seg.mode, scale, sw, sh), aspect, sw, sh, seg.zoom * sw)
            if cam is None:
                cam = target
            else:
                cam = [c + (g - c) * 0.09 for c, g in zip(cam, target)]
            compose(unmark(frame), cam, seg.caption, i / FPS, length)
            emit()
            last_frame, last_crop = frame, list(cam)
            gt += 1 / FPS
        src.close()

    # end card on the last shot
    n_end = int(end_len * FPS)
    for i in range(n_end):
        compose(last_frame, last_crop, None, i / FPS, end_len, end_card=True)
        emit()
        gt += 1 / FPS

    if proc is not None:
        proc.stdin.close()
        proc.wait()
    return gt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=str(ROOT / "promo" / "raw" / "windows-2025"))
    ap.add_argument("--format", choices=sorted(CARDS), default="4x5")
    ap.add_argument("--scale", type=float, default=2.1, help="cat size used in the recording")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("-o", "--output")
    args = ap.parse_args()
    raw = Path(args.raw)
    if args.stills:
        render(raw, args.format, None, True, args.scale)
        return
    suffix = "" if args.format == "4x5" else "-" + args.format
    out = Path(args.output or ROOT / "promo" / f"desktop-cat-windows{suffix}.mp4")
    silent = out.with_name(out.stem + "-silent.mp4")
    total = render(raw, args.format, silent, False, args.scale)
    wav = out.with_suffix(".wav")
    mv.make_soundtrack(wav, total)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest",
         "-movflags", "+faststart", str(out)],
        check=True,
    )  # fmt: skip
    silent.unlink()
    wav.unlink()
    print("wrote", out, f"({total:.1f}s)")


if __name__ == "__main__":
    main()
