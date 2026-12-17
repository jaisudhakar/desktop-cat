# PyInstaller spec for Desktop Cat (Linux and Windows).
#   pyinstaller --noconfirm packaging/desktop-cat.spec
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
IS_WIN = sys.platform.startswith("win")

# Qt pieces we never use; leaving them out keeps the bundle small.
EXCLUDES = [
    "tkinter", "unittest", "pydoc", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtSql", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvg",
]

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / "assets" / "icon.png"), "assets")],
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
    name="desktop-cat",
    console=False,
    icon=str(ROOT / "assets" / "icon.ico") if IS_WIN else None,
    version=str(ROOT / "packaging" / "windows" / "version_info.txt") if IS_WIN else None,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="desktop-cat", upx=False)
