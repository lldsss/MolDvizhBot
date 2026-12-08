"""Настройки доступа и исходные данные для новой игры."""

import os


def _read_admin_id() -> int | None:
    value = os.environ.get("BOT_ADMIN_ID", "").strip()
    if not value:
        return None
    try:
        admin_id = int(value)
    except ValueError:
        message = "BOT_ADMIN_ID должен быть положительным числом."
        raise SystemExit(message) from None
    if not 0 < admin_id < 2**52:
        raise SystemExit("BOT_ADMIN_ID вне диапазона Telegram ID.")
    return admin_id


BOT_VERSION = "1.0"
ADMIN_ID = _read_admin_id()
COOLDOWN = 3600
LEVEL_CD = 180
LEVEL_PRIM = 5
CHANNEL_ID = -1003041436132
WHITELIST = (-4957299085, -4900804206, -1003636019065)
if ADMIN_ID is not None:
    WHITELIST += (ADMIN_ID,)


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

STANDARD_ITEMS = [
    {"name": "болторез", "price": 20, "cd": 20, "prim": 0, "level": 0},
    {"name": "болгарка", "price": 40, "cd": 40, "prim": 0, "level": 0},
    {"name": "балаклава", "price": 20, "cd": 0, "prim": 20, "level": 0},
    {"name": "листик с залазами", "price": 15, "cd": 0, "prim": 0, "level": 2},
]
