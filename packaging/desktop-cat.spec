# PyInstaller spec for Desktop Cat (Linux and Windows).
#   pyinstaller --noconfirm packaging/desktop-cat.spec
# Set DESKTOP_PET_EDITION=lion to build Desktop Lion instead.
import os
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
IS_WIN = sys.platform.startswith("win")
LION = os.environ.get("DESKTOP_PET_EDITION", "cat").strip().lower() == "lion"
APP = "desktop-lion" if LION else "desktop-cat"
LAUNCHER = "launcher_lion.py" if LION else "launcher.py"
ASSETS = ROOT / "assets" / "lion" if LION else ROOT / "assets"

# Qt pieces we never use; leaving them out keeps the bundle small.
EXCLUDES = [
    "tkinter", "unittest", "pydoc", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtSql", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvg",
]

a = Analysis(
    [str(ROOT / "packaging" / LAUNCHER)],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ASSETS / "icon.png"), "assets")],
    hiddenimports=["PySide6.QtNetwork"],
    excludes=EXCLUDES,
    noarchive=False,
)
# Qt plugins drag in libraries a 2D pet never touches (QML, PDF, GTK theme,
# software OpenGL, image codecs, translations).  Drop them.
DROP = (
    "Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6VirtualKeyboard", "Qt6Svg", "Qt6OpenGL",
    "qgtk3", "libgtk-3", "libgdk-3", "opengl32sw", "Qt/translations", "Qt\\translations",
    "eglfs", "EglFs", "EglFS", "WlShell", "egldeviceintegrations", "minimalegl", "wayland", "Wayland",
    "qpdf", "qsvg", "qwebp", "qtiff", "qjpeg", "qgif", "qicns", "qtga", "qwbmp", "qtvirtualkeyboard",
)


def _keep(entry):
    name = entry[0].replace("\\", "/")
    return not any(d.replace("\\", "/") in name for d in DROP)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP,
    console=False,
    icon=str(ASSETS / "icon.ico") if IS_WIN else None,
    version=str(ROOT / "packaging" / "windows" / "version_info.txt") if IS_WIN else None,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP, upx=False)
