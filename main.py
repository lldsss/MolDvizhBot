"""Запуск Telegram-бота в режиме long polling."""

import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseEventIsolation, StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.commands import register_commands
from bot.config import ADMIN_IDS
from bot.handlers import router
from database.base import base_run


class EventEditorStorage(MemoryStorage):
    async def get_state(self, key: StorageKey) -> str | None:
        # Aiogram checks every incoming update, including unregistered chats.
        record = self.storage.get(key)
        return record.state if record else None


class EventEditorIsolation(BaseEventIsolation):
    """Упорядочивает обновления во время административных диалогов."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def lock(self, key: StorageKey) -> AsyncIterator[None]:
        if key.user_id in ADMIN_IDS:
            async with self._lock:
                yield
        else:
            yield

    async def close(self) -> None:
        pass


async def main() -> None:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Для запуска задайте переменную окружения BOT_TOKEN.")

    async with Bot(token=token) as bot:
        await base_run()
        await register_commands(bot)
        dispatcher = Dispatcher(
            storage=EventEditorStorage(),
            events_isolation=EventEditorIsolation(),
        )
        dispatcher.include_router(router)
        await dispatcher.start_polling(
            bot,
            tasks_concurrency_limit=32,
            close_bot_session=False,
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
