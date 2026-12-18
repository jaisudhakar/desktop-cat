"""Entry script for the Desktop Lion PyInstaller build: same app, lion edition."""
import os
import sys

os.environ["DESKTOP_PET_EDITION"] = "lion"

from desktop_cat.main import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
