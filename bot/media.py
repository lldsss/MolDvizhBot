"""Prepare bundled photos, public image URLs and Telegram file IDs."""

import asyncio
import hashlib
import logging
import re
import socket
import ssl
from collections import OrderedDict
from io import BytesIO
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

import certifi
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    BufferedInputFile, FSInputFile, InlineKeyboardMarkup, Message,
)
from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector
from aiohttp.resolver import ThreadedResolver
from PIL import Image, ImageOps

from bot.config import BOT_VERSION
from telegram_catalog.objects import (
    ABANDONMENTS,
    ROOFS,
    SHELTERS,
    TRAINS,
    VOKZAL_1853_PHOTO,
)

logger = logging.getLogger(__name__)
CATALOG = Path(__file__).resolve().parents[1] / "telegram_catalog"
DEFAULT_PHOTOS = {
    (category, obj["name"]): obj["photo"]
    for category, objects in (
        ("roof", ROOFS), ("ride", TRAINS), ("stalk", ABANDONMENTS), ("dig", SHELTERS)
    )
    for obj in objects
}
BUNDLED_URLS = {
    url: f"photos/source_{hashlib.sha256(url.encode()).hexdigest()[:16]}.jpg"
    for url in DEFAULT_PHOTOS.values() if url.startswith("https://")
}
VOKZAL_CREDIT = (
    '\n📷 <a href="https://commons.wikimedia.org/wiki/File:'
    'Варшавский_вокзал_в_Санкт-Петербурге_2023_01.jpg">Никонико962</a>'
    ' · CC BY-SA 4.0'
)


CATEGORY_PHOTOS = {
    "dig": "photos/photo_1140230_0.jpg",
    "roof": "photos/dom_na_begovoy.jpg",
    "ride": DEFAULT_PHOTOS[("ride", "ЭП2Д")],
    "stalk": "photos/photo_1129331_0.jpg",
}
CATEGORY_PHOTO_NOTE = "\n📷 Иллюстрация категории"


PHOTO_HOSTS = {
    urlsplit(item["photo"]).netloc
    for group in (ROOFS, TRAINS, SHELTERS, ABANDONMENTS)
    for item in group
    if item["photo"].startswith("https://")
} | {
    "avatars.mds.yandex.net",
    "i.pinimg.com",
    "i.ytimg.com",
    "yandex-images.clstorage.net",
}
PHOTO_SLOTS = asyncio.Semaphore(2)
MAX_SOURCE_BYTES = 5_000_000
MAX_SOURCE_PIXELS = 20_000_000
IMAGE_TLS = ssl.create_default_context(cafile=certifi.where())
FILE_ID_CACHE_SIZE = 512
_file_ids: OrderedDict[tuple[Bot, str], str] = OrderedDict()


class PublicPhotoResolver(ThreadedResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        addresses = await super().resolve(host, port, family)
        public = []
        for address in addresses:
            ip = ip_address(address["host"])
            if ip.is_global and not ip.is_multicast:
                public.append(address)
        if not public:
            raise OSError("Photo host has no public address")
        return public


def jpeg_bytes(source: bytes) -> bytes:
    with Image.open(BytesIO(source), formats=("JPEG", "PNG", "WEBP")) as img:
        if img.width * img.height > MAX_SOURCE_PIXELS:
            raise ValueError("Photo dimensions are too large")
        # Decode and resize before uploading, including URLs serving WebP.
        img.thumbnail((1600, 1600))
        photo = ImageOps.exif_transpose(img)
        output = BytesIO()
        photo.convert("RGB").save(output, "JPEG", quality=86)
        return output.getvalue()


async def download_catalog_photo(url: str) -> BufferedInputFile | None:
    try:
        address = urlsplit(url)
    except ValueError:
        return None
    if address.scheme != "https" or address.netloc not in PHOTO_HOSTS:
        return None

    try:
        async with PHOTO_SLOTS:
            resolver = PublicPhotoResolver()
            connector = TCPConnector(resolver=resolver, ssl=IMAGE_TLS)
            async with ClientSession(
                connector=connector,
                timeout=ClientTimeout(total=8, sock_connect=3),
                headers={"User-Agent": f"MolDvizhBot/{BOT_VERSION} (catalog photos)"},
            ) as session:
                async with session.get(url, allow_redirects=False) as response:
                    if response.status != 200:
                        raise ValueError(f"HTTP {response.status}")
                    if (response.content_length or 0) > MAX_SOURCE_BYTES:
                        raise ValueError("Photo is too large")
                    data = bytearray()
                    async for chunk in response.content.iter_chunked(64_000):
                        data.extend(chunk)
                        if len(data) > MAX_SOURCE_BYTES:
                            raise ValueError("Photo is too large")
            jpeg = await asyncio.to_thread(jpeg_bytes, bytes(data))
    except (ClientError, TimeoutError, OSError, ValueError,
            Image.DecompressionBombError) as error:
        logger.warning("Фото с %s недоступно (%s)",
                       address.netloc, type(error).__name__)
        return None
    return BufferedInputFile(jpeg, filename="catalog.jpg")


async def resolve_catalog_photo(
    value: str | None,
) -> BufferedInputFile | FSInputFile | str | None:
    picture = telegram_photo(value)
    if isinstance(picture, str) and picture.startswith("https://"):
        return await download_catalog_photo(picture) or picture
    return picture


def catalog_photo_choices(source, category, name, *, category_fallback=False):
    """Сначала фото из базы и каталога, затем иллюстрация для старых карточек."""
    seen = set()
    for value in (source, DEFAULT_PHOTOS.get((category, name))):
        if value and value not in seen:
            seen.add(value)
            yield value, VOKZAL_CREDIT if value == VOKZAL_1853_PHOTO else ""
    fallback = CATEGORY_PHOTOS.get(category)
    if category_fallback and fallback and fallback not in seen:
        yield fallback, CATEGORY_PHOTO_NOTE


async def reply_with_catalog_photo(
    message: Message, source: str | None, caption: str, *,
    category: str, name: str, keyboard: InlineKeyboardMarkup | None = None,
    category_fallback: bool = False,
) -> Message | None:
    if not source and not category_fallback:
        return None
    for candidate, suffix in catalog_photo_choices(
        source, category, name, category_fallback=category_fallback,
    ):
        sent = await _reply_photo(message, candidate, caption + suffix, keyboard)
        if sent:
            return sent
    return None


async def _reply_photo(
    message: Message, source: str, caption: str, keyboard: InlineKeyboardMarkup | None,
) -> Message | None:
    options = dict(caption=caption, parse_mode="HTML", reply_markup=keyboard)
    key = (message.bot, source)
    file_id = _file_ids.get(key)
    if file_id:
        try:
            sent = await message.reply_photo(file_id, **options)
            if _file_ids.get(key) == file_id:
                _file_ids.move_to_end(key)
            return sent
        except TelegramBadRequest:
            if _file_ids.get(key) == file_id:
                _file_ids.pop(key)

    photo = await resolve_catalog_photo(source)
    if not photo:
        return None
    try:
        sent = await message.reply_photo(photo, **options)
    except TelegramBadRequest:
        logger.warning("Telegram отклонил фотографию объекта")
        return None

    if isinstance(sent, Message) and sent.photo:
        _file_ids[key] = sent.photo[-1].file_id
        _file_ids.move_to_end(key)
        if len(_file_ids) > FILE_ID_CACHE_SIZE:
            _file_ids.popitem(last=False)
    return sent


def telegram_photo(value: str | None) -> FSInputFile | str | None:
    if not value:
        return None
    candidate = BUNDLED_URLS.get(value, value)
    if re.fullmatch(r"photos/[a-z0-9_]+\.jpg", candidate):
        path = CATALOG / candidate
        if path.is_file() and not path.is_symlink():
            return FSInputFile(path)
    return None if value.startswith("photos/") else value
