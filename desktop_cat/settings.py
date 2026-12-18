"""Settings persistence and "start at login" support for Linux and Windows."""
from __future__ import annotations

import json
import os
import shlex
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .edition import EDITION

APP_ID = EDITION.app_id
APP_NAME = EDITION.app_name
RUN_VALUE = EDITION.folder  # name of the Windows "Run" registry value

SIZES = (("Tiny", 0.8), ("Small", 1.0), ("Medium", 1.25), ("Large", 1.6), ("Huge", 2.1))
DEFAULT_SCALE = 1.25


def config_dir() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / EDITION.folder
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_ID


@dataclass
class Settings:
    cats: list = field(default_factory=list)  # empty -> main() adopts a first cat
    scale: float = DEFAULT_SCALE
    path: str = ""

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = Path(path) if path else config_dir() / "settings.json"
        s = cls(path=str(path))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return s
        cats = data.get("cats")
        if isinstance(cats, list):
            s.cats = [
                {"coat": str(c.get("coat", EDITION.default_coat)), "name": str(c.get("name", EDITION.animal.title()))[:40]}
                for c in cats
                if isinstance(c, dict)
            ][:20]
        try:
            s.scale = min(3.0, max(0.5, float(data.get("scale", DEFAULT_SCALE))))
        except (TypeError, ValueError):
            pass
        return s

    def save(self):
        path = Path(self.path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = asdict(self)
            data.pop("path", None)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as exc:  # never crash the pet over a settings file
            print(f"{APP_ID}: could not save settings: {exc}", file=sys.stderr)


# ---------------------------------------------------------------- autostart


def launch_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    exe = sys.executable
    if sys.platform.startswith("win"):
        pyw = Path(exe).with_name("pythonw.exe")
        if pyw.exists():
            exe = str(pyw)
    return [exe, "-m", "desktop_cat"]


def _linux_autostart_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "autostart" / f"{APP_ID}.desktop"


_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_enabled() -> bool:
    if sys.platform.startswith("win"):
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
                winreg.QueryValueEx(key, RUN_VALUE)
            return True
        except OSError:
            return False
    return _linux_autostart_file().exists()


def set_autostart(enabled: bool) -> bool:
    """Returns True on success."""
    cmd = launch_command()
    try:
        if sys.platform.startswith("win"):
            import subprocess
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
                else:
                    try:
                        winreg.DeleteValue(key, RUN_VALUE)
                    except FileNotFoundError:
                        pass
            return True
        path = _linux_autostart_file()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                f"Comment=A playful {EDITION.animal} that lives on your desktop\n"
                f"Exec={' '.join(shlex.quote(c) for c in cmd)}\n"
                f"Icon={APP_ID}\n"
                "X-GNOME-Autostart-enabled=true\n"
                "Terminal=false\n",
                encoding="utf-8",
            )
        elif path.exists():
            path.unlink()
        return True
    except OSError as exc:
        print(f"{APP_ID}: could not change autostart: {exc}", file=sys.stderr)
        return False
