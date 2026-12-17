"""Write packaging/windows/version_info.txt (Windows file properties) from desktop_cat.__version__."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from desktop_cat import __version__  # noqa: E402

nums = [int(n) for n in re.findall(r"\d+", __version__)[:4]]
nums += [0] * (4 - len(nums))
tup = tuple(nums)

TEMPLATE = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tup}, prodvers={tup}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Desktop Cat'),
      StringStruct('FileDescription', 'Desktop Cat - a playful cat for your desktop'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', 'desktop-cat'),
      StringStruct('OriginalFilename', 'desktop-cat.exe'),
      StringStruct('ProductName', 'Desktop Cat'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

out = ROOT / "packaging" / "windows" / "version_info.txt"
out.write_text(TEMPLATE, encoding="utf-8")
print(f"wrote {out} ({__version__})")
