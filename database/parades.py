"""Набор участников и единый расчёт очков парада в SQLite."""

import json
import sqlite3
from dataclasses import dataclass
from random import randrange
from time import time

from bot.config import PARADE_COOLDOWN_SECONDS
from database.base import OBJECT_TABLES, transaction
from database.requests import USER_UPSERT, _credit_chat

MIN_PLAYERS = 2
MAX_PLAYERS = 15
RECRUITMENT_SECONDS = 3600
PARADE_SECONDS = 5 * 60


@dataclass
class Parade:
    id: int
    category: str
    object_name: str
    base_risk: int
    members: list[int]
    result_xp: int | None
    deadline: int
    result_at: int | None = None
    cancelled_by_owner: bool = False

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Parade":
        return cls(row["id"], row["category"], row["object_name"],
                   row["base_risk"], json.loads(row["members"]), row["result_xp"],
                   row["deadline"], row["result_at"], bool(row["cancelled_by_owner"]))

    @property
    def risk(self) -> int:
        extra_players = max(0, len(self.members) - MIN_PLAYERS)
        return min(90, max(0, self.base_risk + 3 * extra_players))

    @property
    def reward(self) -> int:
        return 10 * max(MIN_PLAYERS, len(self.members))

    @property
    def penalty(self) -> int:
        return self.reward // 2


def _participation_limit(connection, user_id: int, now: int) -> str | None:
    # Старые и новые наборы проверяем под той же блокировкой, что и запись.
    open_parades = connection.execute(
        """
        SELECT p.* FROM parades p WHERE p.result_xp IS NULL AND EXISTS (
            SELECT 1 FROM json_each(p.members) WHERE value = ?
        ) ORDER BY p.deadline
        """,
        (user_id,),
    ).fetchall()
    for row in open_parades:
        parade = Parade.from_row(row)
        _advance(connection, parade, row["chat_id"], now)
        if parade.result_xp is None:
            return "Ты уже записан в другой парад. Дождись его окончания."

    row = connection.execute(
        "SELECT available_at FROM parade_cooldowns WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row and row["available_at"] > now:
        hours, remainder = divmod(row["available_at"] - now, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"⏳ КД на парад. До следующего участия: {hours} ч {minutes} мин {seconds} с."
    return None


@transaction(write=True)
def create(connection, chat_id: int, command_id: int, owner: int) -> Parade | str | None:
    previous = connection.execute(
        "SELECT * FROM parades WHERE chat_id = ? AND command_id = ?",
        (chat_id, command_id),
    ).fetchone()
    if previous:
        return Parade.from_row(previous)

    now = int(time())
    limit = _participation_limit(connection, owner, now)
    if limit:
        return limit
    catalog = " UNION ALL ".join(
        f"SELECT '{category}' AS category, name, prim, min_level, last_level FROM {table}"
        for category, table in OBJECT_TABLES.items()
    )
    obj = connection.execute(
        f"SELECT c.category, c.name, c.prim FROM ({catalog}) c JOIN users u ON u.tg_id = ? "
        "WHERE c.name != '' AND u.level BETWEEN c.min_level AND c.last_level "
        "ORDER BY RANDOM() LIMIT 1",
        (owner,),
    ).fetchone()
    if obj is None:
        return None
    deadline = now + RECRUITMENT_SECONDS
    cursor = connection.execute(
        "INSERT INTO parades "
        "(chat_id, command_id, category, object_name, base_risk, members, deadline) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (chat_id, command_id, obj["category"], obj["name"],
         obj["prim"], json.dumps([owner]), deadline),
    )
    return Parade(cursor.lastrowid, obj["category"], obj["name"],
                  obj["prim"], [owner], None, deadline)


def _settle(connection, parade: Parade, chat_id: int) -> None:
    category = parade.category
    if category not in OBJECT_TABLES:
        raise ValueError("Неизвестная категория объекта")
    failed = randrange(100) < parade.risk
    xp = -parade.penalty if failed else parade.reward
    for player in parade.members:
        connection.execute(
            f"UPDATE users SET xp_{category} = xp_{category} + ?, "
            "xp_total = xp_total + ?, object_status = object_status OR EXISTS "
            "(SELECT 1 FROM levels WHERE levels.level = users.level + 1 "
            "AND levels.object = ?) WHERE tg_id = ?",
            (xp, xp, parade.object_name, player),
        )
        connection.execute(
            "INSERT INTO discoveries VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
            (player, category, parade.object_name),
        )
        _credit_chat(connection, chat_id, player, xp)
    parade.result_xp = xp


def _finish(connection, parade: Parade, chat_id: int, finished_at: int) -> None:
    if len(parade.members) >= MIN_PLAYERS:
        _settle(connection, parade, chat_id)
        available_at = finished_at + PARADE_COOLDOWN_SECONDS
        connection.executemany(
            "INSERT INTO parade_cooldowns (user_id, available_at) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET available_at = "
            "MAX(available_at, excluded.available_at)",
            ((player, available_at) for player in parade.members),
        )
    else:
        # Нулевой результат означает отмену. В сыгранном параде очки ненулевые.
        parade.result_xp = 0
    connection.execute(
        "UPDATE parades SET result_xp = ?, notified = 0 WHERE id = ?", (parade.result_xp, parade.id)
    )


def _start(connection, parade: Parade, started_at: int) -> None:
    parade.result_at = started_at + PARADE_SECONDS
    connection.execute(
        "UPDATE parades SET result_at = ?, notified = 0 WHERE id = ?",
        (parade.result_at, parade.id),
    )


def _advance(connection, parade: Parade, chat_id: int, now: int) -> None:
    if parade.result_xp is not None:
        return
    if parade.result_at is None and now >= parade.deadline:
        if len(parade.members) < MIN_PLAYERS:
            _finish(connection, parade, chat_id, parade.deadline)
            return
        _start(connection, parade, parade.deadline)
    if parade.result_at is not None and now >= parade.result_at:
        _finish(connection, parade, chat_id, parade.result_at)


@transaction()
def member_profiles(connection, parade_id: int) -> list:
    rows = connection.execute(
        """
        SELECT m.value, u.name, u.username FROM parades p, json_each(p.members) m
        LEFT JOIN users u ON u.tg_id = m.value WHERE p.id = ? ORDER BY m.key
        """,
        (parade_id,),
    )
    return [tuple(row) for row in rows]


@transaction(write=True)
def bind_card(connection, parade_id: int, card_id: int, photo_suffix: str | None):
    connection.execute(
        "UPDATE parades SET card_id = ?, photo_suffix = ? "
        "WHERE id = ? AND (card_id IS NULL OR (card_id = ? AND photo_suffix IS NULL))",
        (card_id, photo_suffix, parade_id, card_id)
    )


@transaction()
def due_ids(connection) -> list[int]:
    return [row[0] for row in connection.execute(
        "SELECT id FROM parades WHERE result_xp IS NULL AND COALESCE(result_at, deadline) <= ? "
        "OR (notified = 0 AND (result_at IS NOT NULL OR result_xp IS NOT NULL))",
        (int(time()),),
    )]


@transaction(write=True)
def finish_due(connection, parade_id: int):
    row = connection.execute("SELECT * FROM parades WHERE id = ?", (parade_id,)).fetchone()
    if row is None:
        return None
    parade = Parade.from_row(row)
    _advance(connection, parade, row["chat_id"], int(time()))
    if parade.result_at is None and parade.result_xp is None:
        return None
    if row["notified"] and row["result_xp"] == parade.result_xp:
        return None
    return parade, row["chat_id"], row["command_id"], row["card_id"], row["photo_suffix"]


@transaction(write=True)
def mark_notified(connection, parade: Parade):
    connection.execute(
        "UPDATE parades SET notified = 1 WHERE id = ? AND result_xp IS ? AND result_at IS ?",
        (parade.id, parade.result_xp, parade.result_at),
    )


@transaction(write=True)
def participate(connection, parade_id: int, chat_id: int, user_id: int,
                name: str, action: str, username: str | None = None) -> tuple[Parade | None, str]:
    row = connection.execute(
        "SELECT * FROM parades WHERE id = ? AND chat_id = ?", (parade_id, chat_id)
    ).fetchone()
    if row is None:
        return None, "Парад не найден в этом чате"
    parade = Parade.from_row(row)
    now = int(time())
    _advance(connection, parade, chat_id, now)
    if parade.result_xp is not None:
        return parade, "Набор завершён"
    if parade.result_at is not None:
        return parade, "Парад уже идёт"

    if action == "join":
        if user_id in parade.members:
            return parade, "Ты уже в списке участников"
        if len(parade.members) >= MAX_PLAYERS:
            return parade, "Все 15 мест уже заняты"
        limit = _participation_limit(connection, user_id, now)
        if limit:
            return None, limit
        connection.execute(USER_UPSERT, (user_id, name, username))
        parade.members.append(user_id)
    elif action == "leave":
        if user_id == parade.members[0]:
            return None, "Ты организатор. Чтобы закрыть набор, нажми «Отменить парад»."
        if user_id not in parade.members:
            return None, "Ты не записан в этот парад"
        parade.members.remove(user_id)
    elif action == "cancel":
        if user_id != parade.members[0]:
            return None, "Отменить парад может только организатор"
        connection.execute(
            "UPDATE parades SET result_xp = 0, cancelled_by_owner = 1, notified = 0 WHERE id = ?",
            (parade.id,),
        )
        parade.result_xp = 0
        parade.cancelled_by_owner = True
        return parade, "Парад отменён"
    elif action == "start":
        if user_id != parade.members[0]:
            return parade, "Запустить парад может только организатор"
        if len(parade.members) < MIN_PLAYERS:
            return parade, "Для старта нужны хотя бы два участника"
        _start(connection, parade, now)
        return parade, "Парад начался"
    else:
        return None, "Неизвестное действие"

    connection.execute(
        "UPDATE parades SET members = ? WHERE id = ?",
        (json.dumps(parade.members), parade.id),
    )
    return parade, "Ты в параде!" if action == "join" else "Ты вышел из парада"
