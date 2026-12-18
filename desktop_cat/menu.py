"""Tray icon and context menus."""
from __future__ import annotations

from PySide6.QtGui import QAction, QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QSystemTrayIcon

from . import __version__
from .edition import EDITION
from .palettes import PALETTES
from .render import make_icon_image
from .settings import APP_NAME, SIZES, autostart_enabled, set_autostart

_icon_cache: dict[str, QIcon] = {}


def coat_icon(key: str) -> QIcon:
    if key not in _icon_cache:
        _icon_cache[key] = QIcon(QPixmap.fromImage(make_icon_image(48, PALETTES[key])))
    return _icon_cache[key]


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(make_icon_image(size)))
    return icon


def _title(cat) -> str:
    label = PALETTES[cat.coat].label
    if EDITION.animal in label.lower():  # "White lion", "Lioness"
        return f"{cat.name} the {label.lower()}"
    return f"{cat.name} the {label.lower()} {EDITION.animal}"


def _act(menu: QMenu, text: str, slot, checkable=False, checked=False, icon=None) -> QAction:
    action = QAction(text, menu)
    if icon is not None:
        action.setIcon(icon)
    if checkable:
        action.setCheckable(True)
        action.setChecked(checked)
    action.triggered.connect(slot)
    menu.addAction(action)
    return action


def fill_menu(menu: QMenu, pg, cat=None, toy=None):
    """Populate ``menu`` with actions; cat/toy-specific ones first when given."""
    menu.clear()

    if cat is not None:
        title = menu.addAction(coat_icon(cat.coat), _title(cat))
        title.setEnabled(False)
        _act(menu, "Pet", cat.pet)
        _act(menu, "Give a fish", lambda: pg.drop_fish(near=cat))
        if cat.state in ("sleep", "lie"):
            _act(menu, "Wake up", cat.wake)
        else:
            _act(menu, "Nap time", cat.nap)
        coats = menu.addMenu("Change coat")
        for key, pal in PALETTES.items():
            a = _act(coats, pal.label, lambda _=False, k=key: (cat.set_coat(k), pg.request_save()),
                     checkable=True, checked=key == cat.coat, icon=coat_icon(key))
            a.setCheckable(True)

        def rename():
            name, ok = QInputDialog.getText(None, APP_NAME, "New name:", text=cat.name)
            if ok and name.strip():
                cat.rename(name.strip()[:40])
                pg.request_save()

        _act(menu, "Rename…", rename)
        _act(menu, "Send home (remove)", lambda: pg.remove_cat(cat))
        menu.addSeparator()

    if toy is not None:
        _act(menu, "Put this away", lambda: pg.remove_toy(toy))
        menu.addSeparator()

    add = menu.addMenu(coat_icon(EDITION.default_coat), f"Add a {EDITION.animal}")
    for key, pal in PALETTES.items():
        _act(add, pal.label, lambda _=False, k=key: pg.add_cat(k), icon=coat_icon(key))
    add.addSeparator()
    _act(add, "Surprise me", lambda: pg.add_cat(None))

    _act(menu, "Toss a yarn ball", pg.toss_yarn)
    _act(menu, "Drop a fish", lambda: pg.drop_fish())
    _act(menu, "Laser pointer", lambda checked: pg.set_laser(checked), checkable=True, checked=pg.laser is not None)
    _act(menu, "Clear toys", pg.clear_toys)
    menu.addSeparator()

    sizes = menu.addMenu(f"{EDITION.animal.title()} size")
    group = QActionGroup(sizes)
    for label, scale in SIZES:
        a = _act(sizes, label, lambda _=False, sc=scale: pg.set_scale(sc),
                 checkable=True, checked=abs(pg.scale - scale) < 0.01)
        group.addAction(a)

    _act(menu, f"Hide {EDITION.animals}", lambda checked: pg.set_hidden(checked), checkable=True, checked=pg.hidden)
    _act(menu, "Start at login", lambda checked: set_autostart(checked), checkable=True, checked=autostart_enabled())
    _act(menu, "About", show_about)
    menu.addSeparator()
    _act(menu, "Quit", QApplication.quit)
    return menu


def show_about():
    QMessageBox.about(
        None,
        f"About {APP_NAME}",
        f"<h3>{APP_NAME} {__version__}</h3>"
        f"<p>A little {EDITION.animal} that lives on your desktop.</p>"
        "<ul>"
        f"<li><b>Click</b> a {EDITION.animal} to pet it</li>"
        "<li><b>Drag</b> to pick it up, let go to drop or throw it</li>"
        f"<li><b>Double-click</b> to make it {EDITION.call_verb}</li>"
        "<li><b>Right-click</b> for more</li>"
        "</ul>"
        "<p>Toss it a yarn ball, drop a fish, or turn on the laser pointer and wave your mouse around.</p>",
    )


class Tray:
    def __init__(self, pg):
        self.pg = pg
        self.menu = QMenu()
        self.menu.aboutToShow.connect(lambda: fill_menu(self.menu, pg))
        fill_menu(self.menu, pg)  # some platforms need a populated menu up front
        self.icon = QSystemTrayIcon(app_icon())
        self.icon.setToolTip(APP_NAME)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.show()

    def _activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            # single click on the tray: everyone says hi (and reappears if hidden)
            if self.pg.hidden:
                self.pg.set_hidden(False)
            for cat in self.pg.cats:
                cat.say(EDITION.hello, 1.5)
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.pg.drop_fish()
