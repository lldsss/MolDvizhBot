"""SQLite connections, transactions and backwards-compatible initialization."""

import asyncio
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import wraps
from pathlib import Path
from urllib.parse import quote

from bot.config import LEVELS
from telegram_catalog.objects import (
    ABANDONMENTS,
    BEGOVOY_PHOTO,
    BELART_PHOTO,
    EP2D_PHOTO,
    ROOFS,
    SHELTERS,
    TRAINS,
    VOKZAL_1853_PHOTO,
)

PROJECT_DIR = Path(__file__).resolve().parents[1]
# SQLite допускает только одну запись. Очередь исключает повторные ожидания
# блокировки и оставляет общий пул свободным для чтения и отправки файлов.
_WRITER = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sqlite-write")
EP2D_THUMBNAIL = quote(
    "ЭП2Д-0012,_Russia,_Moscow,_Moskva-Rizhskaya_-_Podmoskovnaya_stretch_"
    "(Trainpix_208508).jpg", safe=""
)
LEGACY_EP2D_PHOTO = (
    "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2b/"
    f"{EP2D_THUMBNAIL}/1200px-{EP2D_THUMBNAIL}"
)
LEGACY_VOKZAL_1853_PHOTO = (
    "https://4traveler.me/sites/default/files/user_images/travel/"
    "St.pt/2024/spb_varshav/DSC05823.jpg"
)
OBJECT_TABLES = {
    "roof": "objects_roof",
    "ride": "objects_ride",
    "stalk": "objects_stalk",
    "dig": "objects_dig",
}

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS moved_objects (
        category TEXT NOT NULL, name TEXT NOT NULL,
        PRIMARY KEY (category, name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS parades (
        id INTEGER PRIMARY KEY,
        chat_id INTEGER NOT NULL, command_id INTEGER NOT NULL,
        category TEXT NOT NULL, object_name TEXT NOT NULL,
        members TEXT NOT NULL, result_xp INTEGER, base_risk INTEGER NOT NULL,
        deadline INTEGER NOT NULL, result_at INTEGER, card_id INTEGER, photo_suffix TEXT,
        cancelled_by_owner INTEGER NOT NULL DEFAULT 0,
        notified INTEGER NOT NULL DEFAULT 0, UNIQUE (chat_id, command_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS parade_cooldowns (
        user_id INTEGER PRIMARY KEY, available_at INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sponsor_channels (
        chat_id INTEGER PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS star_orders (
        payload TEXT PRIMARY KEY NOT NULL, user_id INTEGER NOT NULL,
        item TEXT NOT NULL, amount INTEGER NOT NULL,
        checkout_id TEXT, checkout_at INTEGER, charge_id TEXT UNIQUE,
        active_until INTEGER, refunded INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_star_orders_user_item
    ON star_orders (user_id, item, active_until)
    """,
    """
    CREATE TABLE IF NOT EXISTS shop_discounts (
        item TEXT PRIMARY KEY NOT NULL,
        percent INTEGER NOT NULL CHECK (percent BETWEEN 1 AND 99)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS discoveries (
        user_id INTEGER NOT NULL, category TEXT NOT NULL, name TEXT NOT NULL,
        PRIMARY KEY (user_id, category, name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_scores (
        chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
        xp INTEGER NOT NULL,
        PRIMARY KEY (chat_id, user_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_chat_scores_rank
    ON chat_scores (chat_id, xp DESC, user_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        tg_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL, username TEXT, last_laz_time INTEGER NOT NULL,
        level INTEGER NOT NULL, object_status BOOLEAN NOT NULL,
        xp_total INTEGER NOT NULL, xp_roof INTEGER NOT NULL,
        xp_ride INTEGER NOT NULL, xp_dig INTEGER NOT NULL,
        xp_stalk INTEGER NOT NULL, items JSON NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chats (
        tg_id INTEGER PRIMARY KEY, name TEXT NOT NULL, users JSON NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_activity (
        tg_id INTEGER PRIMARY KEY, first_seen INTEGER, last_seen INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_activity (
        tg_id INTEGER PRIMARY KEY, first_seen INTEGER, last_seen INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS event (
        name TEXT PRIMARY KEY NOT NULL, description TEXT NOT NULL,
        cd INTEGER NOT NULL, prim INTEGER NOT NULL,
        level INTEGER NOT NULL, activated BOOLEAN NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS levels (
        level INTEGER PRIMARY KEY, xp INTEGER NOT NULL, object TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS codes (
        promo TEXT PRIMARY KEY NOT NULL, activations INTEGER NOT NULL,
        xp INTEGER NOT NULL, users JSON NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS items (
        name TEXT PRIMARY KEY NOT NULL, price INTEGER NOT NULL,
        cd INTEGER NOT NULL, prim INTEGER NOT NULL, level INTEGER NOT NULL
    )
    """,
)


def _database_path() -> Path:
    configured = os.environ.get("BOT_DB_PATH")
    if configured:
        return Path(configured)
    if PROJECT_DIR == Path("/app"):
        return PROJECT_DIR / "data" / "db.sqlite3"
    return PROJECT_DIR / "db.sqlite3"


def use_test_database() -> None:
    production = _database_path().resolve()
    test_path = production.with_name("db.test.sqlite3").resolve()
    if test_path == production or (
        test_path.exists() and production.exists() and test_path.samefile(production)
    ):
        raise SystemExit("Для тест-бота нужна отдельная база db.test.sqlite3.")
    os.environ["BOT_DB_PATH"] = str(test_path)


def _run_transaction(function, write, timeout, args, kwargs):
    # Opening an existing file avoids creating an empty, public database
    # when initialization was skipped or a configured path has changed.
    uri = _database_path().resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True, timeout=timeout)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            # Reserve the write lock before reading balances or cooldowns.
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            return function(conn, *args, **kwargs)


def transaction(*, write=False, timeout=15):
    """Run the entire operation on a worker thread with one connection."""
    def decorate(function):
        @wraps(function)
        async def run(*args, **kwargs):
            if write:
                return await asyncio.get_running_loop().run_in_executor(
                    _WRITER, _run_transaction, function, write, timeout, args, kwargs
                )
            return await asyncio.to_thread(
                _run_transaction, function, write, timeout, args, kwargs
            )

        return run

    return decorate


def _initialize_catalog(connection, category, objects):
    # Table names come only from the fixed game categories.
    table = OBJECT_TABLES[category]
    connection.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {table} (
            name TEXT PRIMARY KEY NOT NULL, prim INTEGER NOT NULL,
            xp INTEGER NOT NULL, min_level INTEGER NOT NULL DEFAULT 0,
            last_level INTEGER NOT NULL, photo TEXT NOT NULL
        )
        """
    )
    columns = connection.execute(f"PRAGMA table_info({table})")
    if "min_level" not in {row["name"] for row in columns}:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN "
            "min_level INTEGER NOT NULL DEFAULT 0"
        )
    # Перенос или переименование встроенной карточки переживает перезапуск.
    moved = {
        row["name"] for row in connection.execute(
            "SELECT name FROM moved_objects WHERE category = ?", (category,)
        )
    }
    connection.executemany(
        f"""
        INSERT INTO {table} (name, prim, xp, min_level, last_level, photo)
        VALUES (:name, :prim, :xp, :min_level, :last_level, :photo)
        ON CONFLICT(name) DO NOTHING
        """,
        (
            {"min_level": 0, **item}
            for item in objects
            if item["name"].strip() and item["name"] not in moved
        ),
    )
    connection.executemany(
        f"UPDATE {table} SET photo = :photo WHERE name = :name AND photo = :legacy_photo",
        (item for item in objects if "legacy_photo" in item),
    )


@transaction(write=True)
def _initialize(connection) -> None:
    for statement in SCHEMA:
        connection.execute(statement)

    # Legacy data has a last outing for players, but no first-use dates.
    connection.execute(
        """
        INSERT INTO user_activity (tg_id, last_seen)
        SELECT tg_id, NULLIF(last_laz_time, 0) FROM users WHERE tg_id > 0
        ON CONFLICT(tg_id) DO NOTHING
        """
    )
    connection.execute(
        """
        INSERT INTO chat_activity (tg_id)
        SELECT tg_id FROM chats WHERE tg_id < 0
        ON CONFLICT(tg_id) DO NOTHING
        """
    )

    for category, objects in (
        ("roof", ROOFS),
        ("ride", TRAINS),
        ("dig", SHELTERS),
        ("stalk", ABANDONMENTS),
    ):
        _initialize_catalog(connection, category, objects)

    columns = connection.execute("PRAGMA table_info(parades)")
    if "base_risk" not in {row["name"] for row in columns}:
        # Для удалённых из каталога объектов сохраняем прежний базовый риск.
        connection.execute(
            "ALTER TABLE parades ADD COLUMN base_risk INTEGER NOT NULL DEFAULT 20"
        )
        for category, table in OBJECT_TABLES.items():
            connection.execute(
                f"UPDATE parades SET base_risk = COALESCE(("
                f"SELECT prim FROM {table} WHERE name = parades.object_name"
                "), 20) WHERE category = ? AND result_xp IS NULL",
                (category,),
            )

    columns = {row["name"] for row in connection.execute("PRAGMA table_info(parades)")}
    if "cancelled_by_owner" not in columns:
        connection.execute("ALTER TABLE parades ADD COLUMN cancelled_by_owner INTEGER NOT NULL DEFAULT 0")
    if "result_at" not in columns:
        connection.execute("ALTER TABLE parades ADD COLUMN result_at INTEGER")
    if "username" not in {row["name"] for row in connection.execute("PRAGMA table_info(users)")}:
        connection.execute("ALTER TABLE users ADD COLUMN username TEXT")
    if "deadline" not in columns:
        # Старые наборы получают час с обновления: время их создания неизвестно.
        connection.execute("ALTER TABLE parades ADD COLUMN deadline INTEGER")
        connection.execute("ALTER TABLE parades ADD COLUMN card_id INTEGER")
        connection.execute("ALTER TABLE parades ADD COLUMN photo_suffix TEXT")
        connection.execute("ALTER TABLE parades ADD COLUMN notified INTEGER NOT NULL DEFAULT 0")
        connection.execute(
            "UPDATE parades SET deadline = CAST(strftime('%s','now') AS INTEGER) + 3600, "
            "notified = (result_xp IS NOT NULL)"
        )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_parade_deadline ON parades(deadline) "
        "WHERE result_xp IS NULL"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_parade_pending ON parades(id) "
        "WHERE notified = 0 AND result_xp IS NOT NULL"
    )

    # Update catalog defaults while preserving administrator uploads.
    connection.execute(
        """
        UPDATE objects_roof SET photo = ?
        WHERE name = ? AND photo IN (?, ?)
        """,
        (
            BEGOVOY_PHOTO,
            "ЖК Дом на Беговой",
            "https://www.realty.ru/images/objects/original/novostroyka/"
            "jk_dom_na_begovoy_korp_3_horoshevskoe_sh_12_16_vl_2-20-385/"
            "1_Qsaa%20(4).jpg",
            "https://www.kvartiravmoskve.ru/imagecache/"
            "5798a5fb4225fd2f231c6bf63f9f557c.jpg",
        ),
    )
    connection.execute(
        "UPDATE objects_ride SET photo = ? WHERE name = ? AND photo = ?",
        (EP2D_PHOTO, "ЭП2Д", LEGACY_EP2D_PHOTO),
    )
    connection.execute(
        "UPDATE objects_roof SET photo = ? WHERE name = ? AND photo IN (?, '')",
        (VOKZAL_1853_PHOTO, "Vokzal 1853", LEGACY_VOKZAL_1853_PHOTO),
    )
    connection.execute(
        "UPDATE objects_roof SET photo = ? WHERE name = ? AND photo = ?",
        (
            BELART_PHOTO,
            "ЖК «БелАрт»",
            "https://www.bsn.ru/img/uploads/big/81/"
            "81c7bf99c2bf191d73e2d258ff8905f6.jpg",
        ),
    )

    connection.executemany(
        """
        INSERT INTO levels (level, xp, object) VALUES (:level, :xp, :object)
        ON CONFLICT(level) DO NOTHING
        """,
        LEVELS,
    )
    # Заменяем прежнюю повторяющуюся цель, сохраняя свои настройки каталогов
    # и уже выполненное игроками условие повышения.
    catalog = " UNION ALL ".join(
        f"SELECT name, min_level, last_level FROM {table}"
        for table in OBJECT_TABLES.values()
    )
    connection.executemany(
        f"""
        UPDATE levels SET object = :object
        WHERE level = :level AND object = 'ЖК Дом на Беговой'
          AND EXISTS (
              SELECT 1 FROM ({catalog}) WHERE name = :object
              AND (:level - 1) BETWEEN min_level AND last_level
          )
        """,
        (target for target in LEVELS if 3 <= target["level"] <= 10),
    )
    connection.execute(
        """
        INSERT INTO event (name, description, cd, prim, level, activated)
        SELECT 'Ничего не происходит', '😳', 0, 0, 0, 0
        WHERE NOT EXISTS (SELECT 1 FROM event)
        """
    )
    for score in ("total", *OBJECT_TABLES):
        connection.execute(
            f"CREATE INDEX IF NOT EXISTS idx_users_xp_{score} "
            f"ON users (xp_{score} DESC, tg_id)"
        )


async def base_run() -> None:
    path = _database_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    except FileExistsError:
        pass
    else:
        os.close(descriptor)
    await _initialize()
