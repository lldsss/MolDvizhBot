"""Управление обязательными каналами спонсоров."""

from database.base import transaction


@transaction()
def list_channels(connection) -> list:
    return [
        (row["chat_id"], row["name"], row["url"])
        for row in connection.execute(
            "SELECT chat_id, name, url FROM sponsor_channels ORDER BY chat_id"
        )
    ]


@transaction(write=True)
def save_channel(connection, chat_id: int, name: str, url: str) -> None:
    connection.execute(
        """
        INSERT INTO sponsor_channels (chat_id, name, url) VALUES (?, ?, ?)
        ON CONFLICT(chat_id) DO UPDATE
        SET name = excluded.name, url = excluded.url
        """,
        (chat_id, name, url),
    )


@transaction(write=True)
def delete_channel(connection, chat_id: int) -> None:
    connection.execute(
        "DELETE FROM sponsor_channels WHERE chat_id = ?", (chat_id,)
    )
