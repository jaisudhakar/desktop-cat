"""Which animal this build is: the classic cat, or the lion edition.

The edition comes from the DESKTOP_PET_EDITION environment variable ("cat" or
"lion"); the packaged Desktop Lion app sets it in its launcher, so the same code
builds both apps.  Everything that differs between them (names, sounds, the
settings folder, coats) is read from here.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Edition:
    key: str
    app_name: str  # "Desktop Cat"
    app_id: str  # "desktop-cat": Linux config folder, autostart file, single-instance name
    folder: str  # "DesktopCat": Windows settings folder, Run key, organisation
    animal: str  # "cat"
    animals: str  # "cats"
    default_coat: str
    first_name: str  # the first pet you get
    names: tuple
    calls: tuple  # double-click / idle chatter
    happy: tuple  # being petted
    startled: tuple  # bumped or dropped hard
    playful: tuple  # pouncing on a toy
    upset: str  # petted too much
    surprised: str  # woken suddenly
    hello: str  # tray click
    call_verb: str  # "meow"


CAT = Edition(
    key="cat",
    app_name="Desktop Cat",
    app_id="desktop-cat",
    folder="DesktopCat",
    animal="cat",
    animals="cats",
    default_coat="orange",
    first_name="Mochi",
    names=(
        "Mochi", "Luna", "Biscuit", "Pumpkin", "Ziggy", "Nori", "Tofu", "Pepper", "Miso",
        "Olive", "Sushi", "Ginger", "Pixel", "Noodle", "Mango", "Socks", "Waffles", "Bean",
    ),
    calls=("Meow!", "Mrrp?", "Mew", "Mrow!", "Nya~", "Prrrt"),
    happy=("Purr~", "Mrrp!", "Prrr", "♥"),
    startled=("Mrow!", "Oof!", "Hmph"),
    playful=("Mrrp!", "Hehe", "Nya!"),
    upset="Hss!",
    surprised="Mrr?!",
    hello="Meow?",
    call_verb="meow",
)

LION = Edition(
    key="lion",
    app_name="Desktop Lion",
    app_id="desktop-lion",
    folder="DesktopLion",
    animal="lion",
    animals="lions",
    default_coat="lion",
    first_name="Leo",
    names=(
        "Leo", "Sunny", "Rory", "Goldie", "Kibo", "Zuri", "Jabari", "Amani", "Tau", "Asha",
        "Duma", "Kito", "Sahara", "Rafi", "Nuru", "Imara", "Baraka", "Ayo", "Taji", "Mosi",
    ),
    calls=("ROAR!", "Rawr!", "Grr~", "Rrrr", "Roar!", "Hrrm?"),
    happy=("Rrrr~", "Purr~", "Grr♥", "♥"),
    startled=("Grr!", "Oof!", "Hmph"),
    playful=("Rawr!", "Hehe", "Grr!"),
    upset="GRRR!",
    surprised="Rrr?!",
    hello="Roar?",
    call_verb="roar",
)

EDITIONS = {e.key: e for e in (CAT, LION)}

EDITION: Edition = EDITIONS.get(os.environ.get("DESKTOP_PET_EDITION", "cat").strip().lower(), CAT)
