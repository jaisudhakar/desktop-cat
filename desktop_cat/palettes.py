"""Coat colours for the cats (and the lions of the lion edition)."""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtGui import QColor

from .edition import EDITION


@dataclass(frozen=True)
class Palette:
    key: str
    label: str
    fur: QColor
    dark: QColor  # far-side legs, shading
    belly: QColor  # muzzle, chest, belly
    eye: QColor
    stripe: QColor | None = None
    points: QColor | None = None  # siamese-style dark ears / tail / legs / mask
    patches: tuple = field(default_factory=tuple)  # ((QColor, x, y, w, h), ...) in body coords
    head_patches: tuple = field(default_factory=tuple)  # same, relative to head centre
    outline: QColor = field(default_factory=lambda: QColor("#3a2a24"))
    nose: QColor = field(default_factory=lambda: QColor("#f08f9a"))
    inner_ear: QColor = field(default_factory=lambda: QColor("#f4b0b8"))
    socks: QColor | None = None
    # lion edition
    mane: QColor | None = None  # outer mane; drawn behind the head when set
    mane_inner: QColor | None = None
    tuft: QColor | None = None  # tassel at the end of the tail
    round_ears: bool = False


def _c(hex_: str) -> QColor:
    return QColor(hex_)


CAT_PALETTES: dict[str, Palette] = {
    p.key: p
    for p in (
        Palette(
            key="orange",
            label="Orange tabby",
            fur=_c("#f2a341"),
            dark=_c("#d4822e"),
            belly=_c("#fde6c4"),
            eye=_c("#7cc243"),
            stripe=_c("#c8691f"),
        ),
        Palette(
            key="black",
            label="Black",
            fur=_c("#2e2d33"),
            dark=_c("#1c1b20"),
            belly=_c("#45444c"),
            eye=_c("#f2c53d"),
            outline=_c("#101014"),
            nose=_c("#5b4a50"),
            inner_ear=_c("#6d5a60"),
        ),
        Palette(
            key="grey",
            label="Grey tabby",
            fur=_c("#a3a9b2"),
            dark=_c("#7f8590"),
            belly=_c("#e3e5e8"),
            eye=_c("#5fb3c9"),
            stripe=_c("#6b717c"),
        ),
        Palette(
            key="white",
            label="White",
            fur=_c("#f8f6f1"),
            dark=_c("#dcd8ce"),
            belly=_c("#ffffff"),
            eye=_c("#5aa7e8"),
            outline=_c("#8a7f78"),
        ),
        Palette(
            key="tuxedo",
            label="Tuxedo",
            fur=_c("#2e2d33"),
            dark=_c("#1c1b20"),
            belly=_c("#f7f5f0"),
            eye=_c("#9bd04b"),
            outline=_c("#101014"),
            socks=_c("#f7f5f0"),
            head_patches=((_c("#f7f5f0"), -6, 1, 16, 13),),
        ),
        Palette(
            key="calico",
            label="Calico",
            fur=_c("#f8f4ec"),
            dark=_c("#ddd6c8"),
            belly=_c("#ffffff"),
            eye=_c("#d9a733"),
            outline=_c("#6e5a4e"),
            patches=(
                (_c("#e8933a"), -30, -16, 26, 20),
                (_c("#2f2b2b"), -2, -18, 20, 16),
                (_c("#e8933a"), 14, -10, 18, 14),
            ),
            head_patches=(
                (_c("#e8933a"), -18, -16, 18, 16),
                (_c("#2f2b2b"), 4, -17, 14, 12),
            ),
        ),
        Palette(
            key="siamese",
            label="Siamese",
            fur=_c("#efe2cd"),
            dark=_c("#d6c5aa"),
            belly=_c("#f8f0e2"),
            eye=_c("#4f9de0"),
            points=_c("#5a463b"),
            outline=_c("#4a3a32"),
            inner_ear=_c("#8a6f62"),
        ),
    )
}

_LION_OUTLINE = _c("#4a3020")

LION_PALETTES: dict[str, Palette] = {
    p.key: p
    for p in (
        Palette(
            key="lion",
            label="Lion",
            fur=_c("#e3ab52"),
            dark=_c("#c48c3c"),
            belly=_c("#f7e2b8"),
            eye=_c("#e09a26"),
            outline=_LION_OUTLINE,
            nose=_c("#8c5848"),
            inner_ear=_c("#c98a5c"),
            mane=_c("#a3602a"),
            mane_inner=_c("#c27834"),
            tuft=_c("#6e3f1c"),
            round_ears=True,
        ),
        Palette(
            key="lioness",
            label="Lioness",
            fur=_c("#dcab62"),
            dark=_c("#bf8f48"),
            belly=_c("#f6e4c2"),
            eye=_c("#d69128"),
            outline=_LION_OUTLINE,
            nose=_c("#946052"),
            inner_ear=_c("#c98f66"),
            tuft=_c("#6e3f1c"),
            round_ears=True,
        ),
        Palette(
            key="white_lion",
            label="White lion",
            fur=_c("#f4ecdc"),
            dark=_c("#ddd0b6"),
            belly=_c("#fffaf0"),
            eye=_c("#5d9fd6"),
            outline=_c("#8a7460"),
            nose=_c("#e3a29c"),
            inner_ear=_c("#ebc0b0"),
            mane=_c("#e2cda4"),
            mane_inner=_c("#efe0c0"),
            tuft=_c("#cdb48a"),
            round_ears=True,
        ),
        Palette(
            key="black_mane",
            label="Black-maned lion",
            fur=_c("#d9a24c"),
            dark=_c("#b9843a"),
            belly=_c("#f3dcae"),
            eye=_c("#e3a02a"),
            outline=_c("#3a2618"),
            nose=_c("#7a4a3c"),
            inner_ear=_c("#b9805a"),
            mane=_c("#3b2a20"),
            mane_inner=_c("#5c3d26"),
            tuft=_c("#2b1d15"),
            round_ears=True,
        ),
        Palette(
            key="red_mane",
            label="Red-maned lion",
            fur=_c("#e6a24a"),
            dark=_c("#c7853a"),
            belly=_c("#f8e0b4"),
            eye=_c("#dc9424"),
            outline=_LION_OUTLINE,
            nose=_c("#8c5040"),
            inner_ear=_c("#cf8a58"),
            mane=_c("#b0461e"),
            mane_inner=_c("#cf672a"),
            tuft=_c("#7a2d12"),
            round_ears=True,
        ),
    )
}

PALETTE_SETS = {"cat": CAT_PALETTES, "lion": LION_PALETTES}
PALETTES: dict[str, Palette] = PALETTE_SETS[EDITION.key]
DEFAULT_PALETTE = EDITION.default_coat


def get_palette(key: str) -> Palette:
    return PALETTES.get(key, PALETTES[DEFAULT_PALETTE])
