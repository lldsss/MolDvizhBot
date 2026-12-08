"""Prepare bundled photos, public image URLs and Telegram file IDs."""

import asyncio
import logging
import re
import socket
import ssl
from io import BytesIO
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

import certifi
from aiogram.types import BufferedInputFile, FSInputFile
from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector
from aiohttp.resolver import ThreadedResolver
from PIL import Image, ImageOps

from telegram_catalog.objects import (
    ABANDONMENTS,
    BEGOVOY_PHOTO,
    ROOFS,
    SHELTERS,
    TRAINS,
)

logger = logging.getLogger(__name__)
CATALOG = Path(__file__).resolve().parents[1] / "telegram_catalog"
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
PHOTO_CREDITS = {
    BEGOVOY_PHOTO: (
        '\n\n📷 <a href="https://commons.wikimedia.org/wiki/'
        'File:Moscow,_closeup_of_the_Dom_na_Begovoy_building_(19187645991).jpg">'
        'Gennady Grachev</a>, '
        '<a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>'
    ),
}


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
                headers={"User-Agent": "MolDvizhBot/1.0 (catalog photos)"},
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
