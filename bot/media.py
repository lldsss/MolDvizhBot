"""Prepare bundled photos, public image URLs and Telegram file IDs."""

import re
from pathlib import Path

from aiogram.types import FSInputFile

from telegram_catalog.objects import BEGOVOY_PHOTO

CATALOG = Path(__file__).resolve().parents[1] / "telegram_catalog"
PHOTO_CREDITS = {
    BEGOVOY_PHOTO: (
        '\n\n📷 <a href="https://commons.wikimedia.org/wiki/'
        'File:Moscow,_closeup_of_the_Dom_na_Begovoy_building_(19187645991).jpg">'
        'Gennady Grachev</a>, '
        '<a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>'
    ),
}


def telegram_photo(value: str | None) -> FSInputFile | str | None:
    if not value:
        return None
    if not value.startswith("photos/"):
        return value
    if re.fullmatch(r"photos/[a-z0-9_]+\.jpg", value):
        path = CATALOG / value
        if path.is_file() and not path.is_symlink():
            return FSInputFile(path)
    return None
