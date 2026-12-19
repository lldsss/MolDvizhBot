"""Настройки доступа и исходные данные для новой игры."""

import os
from datetime import timedelta, timezone


def _read_admin_ids() -> tuple[int, ...]:
    value = os.environ.get("BOT_ADMIN_ID", "").strip()
    if not value:
        return ()
    admin_ids = []
    for part in value.split(","):
        part = part.strip()
        try:
            admin_id = int(part)
        except ValueError:
            raise SystemExit(
                "BOT_ADMIN_ID должен содержать один или несколько ID "
                "через запятую."
            ) from None
        if not 0 < admin_id < 2**52:
            raise SystemExit("BOT_ADMIN_ID вне диапазона Telegram ID.")
        admin_ids.append(admin_id)
    return tuple(dict.fromkeys(admin_ids))


BOT_VERSION = "1.1b"
MOSCOW = timezone(timedelta(hours=3))
ADMIN_IDS = _read_admin_ids()
PAYMENT_SUPPORT_ID = ADMIN_IDS[0] if ADMIN_IDS else None
COOLDOWN = 30 * 60
PARADE_COOLDOWN_SECONDS = 4 * 60 * 60
LEVEL_CD = 180
LEVEL_PRIM = 5
CHANNEL_ID = -1005849676806
CHANNEL_URL = "https://t.me/Mdbotchanel"
CHANNEL_NAME = "Канал разработчиков"

COLLECTIONS = {
    "roof": "🏙 Крыши",
    "ride": "🚆 Поезда",
    "stalk": "🏚 Заброшенные объекты",
    "dig": "🔦 Подземные объекты",
}

ACTIONS = {
    "roof": (
        "руфануть",
        "руфанул",
        (
            "но ты свалился",
            "но тебя приняли",
            "но не смог сломать замок",
        ),
    ),
    "ride": (
        "катнуть",
        "катнул",
        (
            "но ты слетел",
            "но тебя приняли ТБ",
            "но тебя убило пантачом",
        ),
    ),
    "stalk": (
        "залезть на",
        "залез на",
        (
            "но тебя приняли",
            "но на тебя упал потолок",
        ),
    ),
    "dig": (
        "залезть в",
        "залез в",
        (
            "но ты застрял в вентшахте",
            "но тебя приняли",
            "но тебя спалила бабка",
        ),
    ),
}

LEVELS = [
    {"level": 1, "xp": 100, "object": "ЖК Дом на Беговой"},
    {"level": 2, "xp": 200, "object": "ЭП2Д"},
    {"level": 3, "xp": 300, "object": "Заброшенная обсерватория"},
    {"level": 4, "xp": 400, "object": "Подземная лаборатория метрологии"},
    {"level": 5, "xp": 500, "object": "Здание Президиума РАН"},
    {"level": 6, "xp": 600, "object": "Финист"},
    {"level": 7, "xp": 700, "object": "Заброшенная бумажная фабрика"},
    {"level": 8, "xp": 800, "object": "Главное здание МГУ"},
    {"level": 9, "xp": 900, "object": "Противорадиационное укрытие"},
    {"level": 10, "xp": 1000, "object": "Останкинская телебашня"},
]
