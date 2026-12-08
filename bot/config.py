"""Настройки доступа и исходные данные для новой игры."""

import os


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


BOT_VERSION = "1.0a"
ADMIN_IDS = _read_admin_ids()
PAYMENT_SUPPORT_ID = ADMIN_IDS[0] if ADMIN_IDS else None
COOLDOWN = 3600
LEVEL_CD = 180
LEVEL_PRIM = 5
CHANNEL_ID = -1003041436132
CHANNEL_URL = "https://t.me/rooferskiybotchannel"
CHANNEL_NAME = "Канал разработчика"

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
    {"level": 3, "xp": 300, "object": "ЖК Дом на Беговой"},
    {"level": 4, "xp": 400, "object": "ЖК Дом на Беговой"},
    {"level": 5, "xp": 500, "object": "ЖК Дом на Беговой"},
    {"level": 6, "xp": 600, "object": "ЖК Дом на Беговой"},
    {"level": 7, "xp": 700, "object": "ЖК Дом на Беговой"},
    {"level": 8, "xp": 800, "object": "ЖК Дом на Беговой"},
    {"level": 9, "xp": 900, "object": "ЖК Дом на Беговой"},
    {"level": 10, "xp": 1000, "object": "ЖК Дом на Беговой"},
]
