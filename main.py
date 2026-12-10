"""Запуск Telegram-бота в режиме long polling."""

import argparse
import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseEventIsolation, StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot import keyboards, parades
from bot.commands import register_commands
from bot.config import ADMIN_IDS
from bot.handlers import router
from bot.test_access import AdminOnly
from database.base import base_run, use_test_database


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


async def main(*, test_bot: bool = False) -> None:
    token_key = "TEST_BOT_TOKEN" if test_bot else "BOT_TOKEN"
    token = os.environ.get(token_key, "").strip()
    if not token:
        raise SystemExit(f"Для запуска задайте переменную окружения {token_key}.")
    if test_bot:
        if not ADMIN_IDS:
            raise SystemExit("Для тест-бота задайте BOT_ADMIN_ID.")
        production = os.environ.get("BOT_TOKEN", "").strip()
        if production and token.partition(":")[0] == production.partition(":")[0]:
            raise SystemExit("Для тест-бота нужен токен отдельного Telegram-бота.")

    async with Bot(token=token) as bot:
        if test_bot:
            identity = await bot.me()
            if identity.username.lower() == keyboards.PRODUCTION_USERNAME:
                raise SystemExit("Для тест-бота нужен отдельный бот в Telegram.")
            use_test_database()
            keyboards.add_group = keyboards.add_group_keyboard(identity.username)
        await base_run()
        await register_commands(bot)
        dispatcher = Dispatcher(
            storage=EventEditorStorage(),
            events_isolation=EventEditorIsolation(),
        )
        if test_bot:
            dispatcher.update.outer_middleware(AdminOnly(ADMIN_IDS))
        dispatcher.include_router(router)
        timer = asyncio.create_task(parades.run_timer(bot))
        try:
            await dispatcher.start_polling(
                bot,
                tasks_concurrency_limit=32,
                close_bot_session=False,
            )
        finally:
            timer.cancel()
            with suppress(asyncio.CancelledError):
                await timer


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Запуск МД-Бота")
    parser.add_argument("--test-bot", action="store_true",
                        help="запустить отдельного бота для администраторов")
    asyncio.run(main(test_bot=parser.parse_args().test_bot))
