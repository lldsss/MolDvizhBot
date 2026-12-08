"""Prepare bundled photos, public image URLs and Telegram file IDs."""

import re
from pathlib import Path

from aiogram.types import FSInputFile

CATALOG = Path(__file__).resolve().parents[1] / "telegram_catalog"


def telegram_photo(value: str | None) -> FSInputFile | str | None:
    if not value:
        return None
    if not value.startswith("photos/"):
        return value
    if re.fullmatch(r"photos/photo_[0-9]+_[0-9]+\.jpg", value):
        path = CATALOG / value
        if path.is_file() and not path.is_symlink():
            return FSInputFile(path)
    return None
