"""Operations for players, game events, leaderboards and promo codes."""

import json
from html import escape
from random import choice, random
from time import time

from bot.config import COOLDOWN, LEVEL_CD, LEVEL_PRIM
from bot.items import SHOP_ITEMS
from database.base import OBJECT_TABLES, transaction
from database.purchases import active_items
from telegram_catalog.rooferskiy import ROOFERSKIY_ROOFS

MAX_INPUT_NUMBER = 2**31 - 1
IMPORTED_ROOF_NAMES = frozenset(roof["name"] for roof in ROOFERSKIY_ROOFS)
SCORE_NAMES = {
    "roof": "руфинг",
    "ride": "зцпч",
    "stalk": "сталкерство",
    "dig": "диггерство",
}

USER_UPSERT = """
    INSERT INTO users (
        tg_id, name, username, last_laz_time, level, object_status, xp_total,
        xp_roof, xp_ride, xp_stalk, xp_dig, items
    ) VALUES (?, ?, ?, 0, 0, 0, 0, 0, 0, 0, 0, '{}')
    ON CONFLICT(tg_id) DO UPDATE SET name = excluded.name, username = excluded.username
    WHERE users.name != excluded.name OR users.username IS NOT excluded.username
"""
CHAT_UPSERT = """
    INSERT INTO chats (tg_id, name, users) VALUES (?, ?, '{}')
    ON CONFLICT(tg_id) DO UPDATE SET name = excluded.name
    WHERE chats.name != excluded.name
"""


@transaction(write=True)
def register_player(connection, tg_id, name, chat_id, chat_name, username=None) -> None:
    connection.execute(USER_UPSERT, (tg_id, name, username))
    connection.execute(CHAT_UPSERT, (chat_id, chat_name))


@transaction(write=True)
def user_register(connection, tg_id: int, name: str, username: str | None = None) -> None:
    connection.execute(USER_UPSERT, (tg_id, name, username))


@transaction(write=True)
def chat_register(connection, tg_id: int, name: str) -> None:
    connection.execute(CHAT_UPSERT, (tg_id, name))


@transaction()
def get_user_data(connection, tg_id: int) -> dict | None:
    row = connection.execute(
        "SELECT * FROM users WHERE tg_id = ?", (tg_id,)
    ).fetchone()
    if row is None:
        return None
    data = dict(row)
    data["object_status"] = bool(row["object_status"])
    data["items"] = json.loads(row["items"])
    return data


@transaction()
def all_chats_ids(connection) -> list[int]:
    return [row[0] for row in connection.execute("SELECT tg_id FROM chats")]


@transaction(write=True)
def delete_chat(connection, tg_id: int) -> None:
    connection.execute("DELETE FROM chats WHERE tg_id = ?", (tg_id,))


@transaction()
def get_global_top(connection, ranking: str | None = None) -> dict:
    top = {}
    for category in ("total", *SCORE_NAMES):
        if ranking is not None and category != ranking:
            continue
        limit = 10 if category == "total" else 3
        rows = connection.execute(
            f"""
            SELECT name, xp_{category} AS xp, level FROM users
            ORDER BY xp_{category} DESC, tg_id LIMIT ?
            """,
            (limit,),
        )
        top[category] = [dict(row) for row in rows]
    return top


def _current_event(connection):
    return connection.execute(
        "SELECT * FROM event ORDER BY rowid LIMIT 1"
    ).fetchone()


@transaction()
def get_event_data_for_admin(connection) -> dict:
    data = dict(_current_event(connection))
    data["activated"] = bool(data["activated"])
    return data


@transaction(write=True)
def event_reset(connection) -> None:
    connection.execute("DELETE FROM event")
    connection.execute(
        """
        INSERT INTO event (name, description, cd, prim, level, activated)
        VALUES ('Ничего не происходит', '😳', 0, 0, 0, 0)
        """
    )


@transaction(write=True)
def set_event_parameters(connection, parameter: str, value: str | int) -> None:
    if parameter in ("name", "description"):
        limit = 128 if parameter == "name" else 2000
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
            raise ValueError("Недопустимая длина текста")
        value = value.strip()
    elif parameter in ("cd", "prim", "level"):
        maximum = {"cd": COOLDOWN, "prim": 100}.get(parameter)
        if maximum is None:
            maximum = connection.execute(
                "SELECT MAX(level) FROM levels"
            ).fetchone()[0]
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"Допустимые значения: от 0 до {maximum}")
    else:
        raise ValueError("Неизвестный параметр ивента")

    connection.execute(
        f"UPDATE event SET {parameter} = ? "
        "WHERE rowid = (SELECT MIN(rowid) FROM event)",
        (value,),
    )


@transaction(write=True)
def set_event_active(connection, active: bool) -> dict | None:
    event = dict(_current_event(connection))
    if bool(event["activated"]) == active:
        return None
    connection.execute(
        "UPDATE event SET activated = ? WHERE name = ?",
        (active, event["name"]),
    )
    event["activated"] = active
    return event


@transaction(write=True)
def play_action(
    connection, tg_id: int, action: str, chat_id: int | None = None
) -> int | dict | None:
    """Return seconds to wait, the awarded object, or None if unavailable."""
    table = OBJECT_TABLES[action]
    user = connection.execute(
        """
        SELECT u.level, u.last_laz_time, u.object_status, l.object AS target
        FROM users u LEFT JOIN levels l ON l.level = u.level + 1
        WHERE u.tg_id = ?
        """,
        (tg_id,),
    ).fetchone()
    if user is None:
        return None
    event = _current_event(connection)
    level = user["level"]
    active = event["activated"]
    event_cd = max(0, event["cd"]) if active else 0
    now = round(time())
    items = [
        SHOP_ITEMS[key]
        for key in active_items(connection, tg_id, now)
        if key in SHOP_ITEMS
    ]
    item_cd = sum(item.cooldown for item in items)
    cooldown = max(COOLDOWN - LEVEL_CD * level - event_cd - item_cd, 600)
    remaining = user["last_laz_time"] + cooldown - now
    if remaining > 0 and user["last_laz_time"]:
        return remaining

    effective_level = level
    if active and event["level"] > 0:
        highest = connection.execute(
            "SELECT MAX(level) FROM levels"
        ).fetchone()[0]
        effective_level = max(level, min(level + event["level"], highest))
    boosted_level = effective_level + sum(item.level for item in items)
    limit = -1 if action == "roof" else 1
    for selection in dict.fromkeys((boosted_level, effective_level)):
        eligible = connection.execute(
            f"""
            SELECT name, prim, xp, photo FROM {table}
            WHERE name != '' AND (
                ? BETWEEN min_level AND last_level
                OR (? BETWEEN min_level AND last_level AND name = ?)
            )
            ORDER BY RANDOM() LIMIT ?
            """,
            (selection, level, user["target"], limit),
        )
        if action == "roof":
            target = user["target"] if not user["object_status"] else None
            obj = _select_roof(eligible, target)
        else:
            obj = eligible.fetchone()
        if obj:
            break
    if obj is None:
        return None

    event_bonus = max(0, event["prim"]) if active else 0
    risk = obj["prim"] - LEVEL_PRIM * level - event_bonus
    risk -= sum(item.risk for item in items)
    failed = random() < risk / 100
    xp = -obj["xp"] // 2 if failed else obj["xp"]
    connection.execute(
        f"""
        UPDATE users SET last_laz_time = ?, xp_{action} = xp_{action} + ?,
            xp_total = xp_total + ?,
            object_status = object_status OR EXISTS (
                SELECT 1 FROM levels WHERE level = ? AND object = ?
            )
        WHERE tg_id = ?
        """,
        (now, xp, xp, level + 1, obj["name"], tg_id),
    )
    added = connection.execute(
        "INSERT INTO discoveries VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
        (tg_id, action, obj["name"]),
    ).rowcount
    _credit_chat(connection, chat_id, tg_id, xp)
    return {
        "new": bool(added),
        "counts": _count_objects(connection, tg_id, action) if added else None,
        "name": obj["name"],
        "photo": obj["photo"],
        "prim": failed,
        "xp": xp,
    }


def _select_roof(eligible, target):
    """Keep the original chance of getting the required roof for a level."""
    original = imported = None
    for roof in eligible:
        if roof["name"] in IMPORTED_ROOF_NAMES and roof["name"] != target:
            if imported is None:
                imported = roof
        elif original is None:
            original = roof
        if original is not None and imported is not None:
            break
    if original is not None and imported is not None and original["name"] != target:
        return choice((original, imported))
    return original if original is not None else imported


def _level_progress(connection, tg_id):
    row = connection.execute(
        """
        SELECT u.level, u.object_status, u.xp_roof, u.xp_ride, u.xp_stalk,
               u.xp_dig, l.xp, l.object
        FROM users AS u LEFT JOIN levels AS l ON l.level = u.level + 1
        WHERE u.tg_id = ?
        """,
        (tg_id,),
    ).fetchone()
    if row is None:
        return None
    requirements = None
    status = None
    if row["xp"] is not None:
        requirements = {"xp": row["xp"], "object": row["object"]}
        status = {
            f"xp_{mode}": row[f"xp_{mode}"] >= row["xp"]
            for mode in SCORE_NAMES
        }
        status["object"] = bool(row["object_status"])
    return {
        "level": row["level"],
        "scores": {mode: row[f"xp_{mode}"] for mode in SCORE_NAMES},
        "requirements": requirements,
        "status": status,
    }


@transaction()
def get_level_progress(connection, tg_id: int) -> dict | None:
    progress = _level_progress(connection, tg_id)
    if progress and progress["requirements"]:
        name = progress["requirements"]["object"]
        progress["commands"] = [
            mode for mode, table in OBJECT_TABLES.items()
            if connection.execute(
                f"SELECT 1 FROM {table} WHERE name = ?", (name,)
            ).fetchone()
        ]
    return progress


@transaction(write=True)
def level_up(connection, tg_id: int) -> int | None:
    progress = _level_progress(connection, tg_id)
    if not progress or not progress["status"]:
        return None
    if not all(progress["status"].values()):
        return None
    connection.execute(
        """
        UPDATE users SET level = level + 1, xp_total = 0, xp_roof = 0,
            xp_ride = 0, xp_stalk = 0, xp_dig = 0, object_status = 0
        WHERE tg_id = ?
        """,
        (tg_id,),
    )
    return progress["level"] + 1


def normalize_promo_code(code: str) -> str:
    code = code.strip().upper()
    if not 1 <= len(code) <= 128 or any(char.isspace() for char in code):
        raise ValueError("Недопустимый промокод")
    return code


@transaction(write=True)
def add_promo(connection, code: str, xp: int, activations: int) -> str:
    code = normalize_promo_code(code)
    if not 1 <= activations <= MAX_INPUT_NUMBER or abs(xp) > MAX_INPUT_NUMBER:
        raise ValueError("Недопустимое число активаций или очков")
    result = connection.execute(
        """
        INSERT INTO codes (promo, xp, activations, users)
        VALUES (?, ?, ?, '[]') ON CONFLICT(promo) DO NOTHING
        """,
        (code, xp, activations),
    )
    if not result.rowcount:
        return "Такой промокод уже существует"
    safe_code = escape(code)
    return (
        f"🎟 Добавлен код <b>{safe_code}</b>\n"
        f"👥 Активаций: {activations}\n"
        f"🎯 Даёт очков: {xp}\n\n"
        f"👉 Чтобы активировать, напиши <code>/promo {safe_code}</code>"
    )


@transaction(write=True)
def use_promo(connection, code: str, tg_id: int, chat_id=None) -> str:
    code = code.strip().upper()
    promo = connection.execute(
        "SELECT * FROM codes WHERE promo = ?", (code,)
    ).fetchone()
    if promo is None:
        return "<b>❌ Такого кода не существует</b>"
    used = json.loads(promo["users"])
    if tg_id in used:
        return "<b>❌ Ты уже активировал этот код</b>"
    if len(used) >= promo["activations"]:
        return "<b>❌ Код достиг лимита активаций</b>"

    category = choice(tuple(SCORE_NAMES))
    xp = promo["xp"]
    result = connection.execute(
        f"UPDATE users SET xp_{category} = xp_{category} + ?, "
        "xp_total = xp_total + ? WHERE tg_id = ?",
        (xp, xp, tg_id),
    )
    if not result.rowcount:
        return "Сначала зарегистрируйся с помощью /start"
    _credit_chat(connection, chat_id, tg_id, xp)
    used.append(tg_id)
    connection.execute(
        "UPDATE codes SET users = ? WHERE promo = ?", (json.dumps(used), code)
    )
    return (
        f"<b>✅ Ты успешно активировал код {escape(code)}!</b>\n"
        f"{xp:+d} очков за {SCORE_NAMES[category]}"
    )


@transaction(write=True)
def delete_all_promo(connection) -> str:
    connection.execute("DELETE FROM codes")
    return "Все коды успешно удалены"


def _credit_chat(connection, chat_id, user_id, xp):
    if chat_id is not None and chat_id < 0:
        connection.execute(
            """
            INSERT INTO chat_scores VALUES (?, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET xp = xp + excluded.xp
            """,
            (chat_id, user_id, xp),
        )


@transaction()
def get_chat_top(connection, chat_id) -> list:
    rows = connection.execute(
        """
        SELECT u.name, s.xp, u.level FROM chat_scores s
        JOIN users u ON u.tg_id = s.user_id
        WHERE s.chat_id=? ORDER BY s.xp DESC, s.user_id LIMIT 10
        """,
        (chat_id,),
    )
    return [dict(row) for row in rows]


def _count_objects(connection, user_id: int, category: str) -> tuple[int, int]:
    table = OBJECT_TABLES[category]
    row = connection.execute(
        f"""
        SELECT COUNT(d.name), COUNT(*) FROM {table} o
        LEFT JOIN discoveries d ON d.name=o.name
            AND d.category=? AND d.user_id=?
        WHERE o.name != ''
        """,
        (category, user_id),
    ).fetchone()
    return row[0], row[1]


def _counts(connection, user_id: int) -> dict:
    return {key: _count_objects(connection, user_id, key) for key in OBJECT_TABLES}


@transaction()
def collection_counts(connection, user_id) -> dict:
    return _counts(connection, user_id)


@transaction()
def profile(connection, user_id: int) -> tuple[dict, dict]:
    row = connection.execute(
        "SELECT name, level, xp_total, xp_roof, xp_ride, xp_stalk, xp_dig "
        "FROM users WHERE tg_id = ?", (user_id,)
    ).fetchone()
    return dict(row), _counts(connection, user_id)


@transaction()
def collection_page(connection, user_id, category, page) -> list:
    table = OBJECT_TABLES[category]
    rows = connection.execute(
        f"""
        SELECT o.name, d.name IS NOT NULL AS found FROM {table} o
        LEFT JOIN discoveries d ON d.name=o.name AND d.category=?
            AND d.user_id=?
        WHERE o.name != '' ORDER BY o.name LIMIT 16 OFFSET ?
        """,
        (category, user_id, (page - 1) * 15),
    )
    return [dict(row) for row in rows]


def _object(connection, category, name):
    table = OBJECT_TABLES[category]
    row = connection.execute(
        f"SELECT * FROM {table} WHERE name = ?", (name,)
    ).fetchone()
    return dict(row) if row else None


@transaction()
def get_object(connection, category, name):
    return _object(connection, category, name)


@transaction()
def browse_objects(connection, category, page, page_size, search: str = ""):
    table = OBJECT_TABLES[category]
    query = f"SELECT name FROM {table} WHERE name != ''"
    params = []
    if search:
        # Встроенный SQLite lower() не меняет регистр кириллицы.
        connection.create_function("casefold", 1, str.casefold)
        query += " AND instr(casefold(name), ?) > 0"
        params.append(search.casefold())
    query += " ORDER BY name LIMIT ? OFFSET ?"
    return [
        row["name"] for row in connection.execute(
            query, (*params, page_size + 1, page * page_size)
        )
    ]


def _move_object(connection, source: str, old_name: str, category: str, name: str):
    if _object(connection, category, name):
        raise ValueError("В выбранной категории уже есть объект с таким названием")
    connection.execute(
        f"DELETE FROM {OBJECT_TABLES[source]} WHERE name = ?", (old_name,)
    )
    connection.execute(
        "INSERT OR IGNORE INTO moved_objects (category, name) VALUES (?, ?)",
        (source, old_name),
    )
    # У игрока со старой базой обе отметки уже могут быть в коллекции.
    connection.execute(
        "UPDATE OR REPLACE discoveries SET category = ?, name = ? "
        "WHERE category = ? AND name = ?",
        (category, name, source, old_name),
    )
    connection.execute(
        "UPDATE parades SET category = ?, object_name = ? "
        "WHERE result_xp IS NULL AND category = ? AND object_name = ?",
        (category, name, source, old_name),
    )
    if old_name != name:
        connection.execute(
            "UPDATE levels SET object = ? WHERE object = ?", (name, old_name)
        )


@transaction(write=True)
def save_object(connection, category, draft, previous, *, source=None):
    table = OBJECT_TABLES[category]
    source = source or category
    name = draft["name"]
    old_name = previous["name"] if previous else name
    if _object(connection, source, old_name) != previous:
        raise ValueError("Карточка изменилась. Откройте редактор заново")
    if previous and (source, old_name) != (category, name):
        _move_object(connection, source, old_name, category, name)
    blocked = connection.execute(
        """
        SELECT level FROM levels WHERE object = ?
        AND (level - 1) NOT BETWEEN ? AND ? LIMIT 1
        """,
        (draft["name"], draft["min_level"], draft["last_level"]),
    ).fetchone()
    if blocked:
        raise ValueError(
            f"Объект нужен для уровня {blocked[0]}. "
            "Проверьте диапазон уровней"
        )
    connection.execute(
        f"""
        INSERT INTO {table} (name, xp, prim, min_level, last_level, photo)
        VALUES (:name, :xp, :prim, :min_level, :last_level, :photo)
        ON CONFLICT(name) DO UPDATE SET xp=excluded.xp, prim=excluded.prim,
            min_level=excluded.min_level, last_level=excluded.last_level,
            photo=excluded.photo
        """,
        draft,
    )
    if previous:
        source_table = OBJECT_TABLES[source]
        gap = connection.execute(
            f"""
            SELECT level FROM (
                SELECT 0 AS level UNION SELECT level FROM levels
            )
            WHERE level BETWEEN ? AND ? AND NOT EXISTS (
                SELECT 1 FROM {source_table}
                WHERE name != '' AND level BETWEEN min_level AND last_level
            ) LIMIT 1
            """,
            (previous["min_level"], previous["last_level"]),
        ).fetchone()
        if gap:
            raise ValueError(
                f"На уровне {gap[0]} в /{source} нужен хотя бы один объект"
            )
