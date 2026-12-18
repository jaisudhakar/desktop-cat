"""Entry point."""
from __future__ import annotations

import argparse
import getpass
import os
import signal
import sys


def _prepare_platform():
    if sys.platform.startswith("linux"):
        # Wayland doesn't let apps place their own windows, which a desktop pet
        # needs to do.  Run through XWayland instead unless the user chose.
        if os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "xcb"


def _parse_args(argv):
    from . import __version__
    from .edition import EDITION
    from .palettes import PALETTE_SETS

    a = EDITION.animal
    coats = ", ".join(PALETTE_SETS[EDITION.key])
    parser = argparse.ArgumentParser(prog=EDITION.app_id, description=f"A playful {a} that lives on your desktop.")
    flags = ["--add-cat"] + ([f"--add-{a}"] if a != "cat" else [])
    parser.add_argument(*flags, dest="add_cat", action="store_true", help=f"add another {a} (also works while running)")
    parser.add_argument("--coat", help=f"coat for the new {a}: {coats}")
    parser.add_argument("--reset", action="store_true", help=f"start over with one {a} and default settings")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args, _unknown = parser.parse_known_args(argv)
    return args


def _server_name() -> str:
    from .edition import EDITION

    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = "user"
    return f"{EDITION.app_id}-{''.join(ch for ch in user if ch.isalnum()) or 'user'}"


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = _parse_args(argv)
    _prepare_platform()

    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    from .edition import EDITION
    from .menu import Tray, app_icon, fill_menu
    from .playground import Playground
    from .settings import APP_NAME, Settings, config_dir

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication([sys.argv[0]] + argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(EDITION.folder)
    app.setDesktopFileName(EDITION.app_id)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())

    # ---- single instance: hand our request to the running copy and leave
    name = _server_name()
    message = "add:" + (args.coat or "") if args.add_cat else "hello"
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(300):
        sock.write(message.encode())
        sock.flush()
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        return 0

    QLocalServer.removeServer(name)  # stale socket from a crash
    server = QLocalServer()
    server.listen(name)

    settings = Settings.load(config_dir() / "settings.json")
    if args.reset:
        settings = Settings(path=settings.path)
    pg = Playground(settings)
    pg.menu_builder = lambda cat, toy: fill_menu(QMenu(), pg, cat, toy)

    def handle_message(msg: str):
        if pg.hidden:
            pg.set_hidden(False)
        if msg.startswith("add:"):
            pg.add_cat(msg[4:] or None)
        else:
            for cat in pg.cats:
                cat.say(EDITION.hello, 1.5)

    def on_connection():
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def read():
            data = bytes(conn.readAll()).decode(errors="ignore").strip()
            if data:
                handle_message(data)
            conn.disconnectFromServer()

        conn.readyRead.connect(read)
        conn.disconnected.connect(conn.deleteLater)

    server.newConnection.connect(on_connection)

    for entry in settings.cats or []:
        pg.add_cat(entry.get("coat"), entry.get("name"), save=False)
    if not pg.cats:
        pg.add_cat(args.coat or EDITION.default_coat, EDITION.first_name, save=False)
    elif args.add_cat:
        pg.add_cat(args.coat)

    tray = Tray(pg) if QSystemTrayIcon.isSystemTrayAvailable() else None
    if tray is None:
        print(f"{EDITION.app_id}: no system tray found; right-click a {EDITION.animal} for the menu.", file=sys.stderr)

    pg.start()
    app.aboutToQuit.connect(pg.shutdown)

    # let Ctrl+C in a terminal quit cleanly
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: app.quit())
    keepalive = QTimer()
    keepalive.timeout.connect(lambda: None)
    keepalive.start(250)

    rc = app.exec()
    del tray
    return rc


if __name__ == "__main__":
    sys.exit(main())
