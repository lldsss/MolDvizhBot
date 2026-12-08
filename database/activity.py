"""First and last interactions for Telegram users and groups."""

from time import time

from database.base import transaction

DAY = 24 * 60 * 60


def _record(connection, table, tg_id, now):
    connection.execute(
        f"""
        INSERT INTO {table} (tg_id, first_seen, last_seen) VALUES (?, ?, ?)
        ON CONFLICT(tg_id) DO UPDATE SET last_seen = excluded.last_seen
        WHERE {table}.last_seen IS NULL OR {table}.last_seen < excluded.last_seen
        """,
        (tg_id, now, now),
    )


@transaction(write=True)
def record_interaction(connection, user_id: int, group_id: int | None) -> None:
    now = int(time())
    _record(connection, "user_activity", user_id, now)
    if group_id is not None:
        _record(connection, "chat_activity", group_id, now)


@transaction()
def summary(connection) -> dict[str, dict[str, int]]:
    cutoff = int(time()) - DAY
    result = {}
    for kind, table in (("users", "user_activity"), ("chats", "chat_activity")):
        row = connection.execute(
            f"""
            SELECT COUNT(*) AS total,
                   COUNT(CASE WHEN last_seen >= ? THEN 1 END) AS active,
                   COUNT(CASE WHEN first_seen >= ? THEN 1 END) AS new
            FROM {table}
            """,
            (cutoff, cutoff),
        ).fetchone()
        result[kind] = dict(row)
    return result
