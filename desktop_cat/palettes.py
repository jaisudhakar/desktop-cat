"""Coat colours for the cats."""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtGui import QColor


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


def _c(hex_: str) -> QColor:
    return QColor(hex_)


PALETTES: dict[str, Palette] = {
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

DEFAULT_PALETTE = "orange"


def get_palette(key: str) -> Palette:
    return PALETTES.get(key, PALETTES[DEFAULT_PALETTE])
