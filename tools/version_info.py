"""Write packaging/windows/version_info.txt (Windows file properties) from desktop_cat.__version__.

Set DESKTOP_PET_EDITION=lion for the Desktop Lion build.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from desktop_cat import __version__  # noqa: E402
from desktop_cat.edition import EDITION  # noqa: E402

NAME, APP_ID, ANIMAL = EDITION.app_name, EDITION.app_id, EDITION.animal

nums = [int(n) for n in re.findall(r"\d+", __version__)[:4]]
nums += [0] * (4 - len(nums))
tup = tuple(nums)

TEMPLATE = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tup}, prodvers={tup}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{NAME}'),
      StringStruct('FileDescription', '{NAME} - a playful {ANIMAL} for your desktop'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', '{APP_ID}'),
      StringStruct('OriginalFilename', '{APP_ID}.exe'),
      StringStruct('ProductName', '{NAME}'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

out = ROOT / "packaging" / "windows" / "version_info.txt"
out.write_text(TEMPLATE, encoding="utf-8")
print(f"wrote {out} ({NAME} {__version__})")
