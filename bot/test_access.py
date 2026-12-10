"""Доступ к локальному тест-боту по Telegram ID администратора."""

from aiogram import BaseMiddleware
from aiogram.types import Update


class AdminOnly(BaseMiddleware):
    def __init__(self, admin_ids: tuple[int, ...]) -> None:
        self.admin_ids = frozenset(admin_ids)

    async def __call__(self, handler, event: Update, data):
        context = data["event_context"]
        user = context.user
        if (user and not user.is_bot and not context.sender_chat
                and user.id in self.admin_ids):
            return await handler(event, data)

        notice = "Тест-бот доступен только администраторам проекта."
        if event.callback_query:
            await event.callback_query.answer(notice, show_alert=True)
        elif event.pre_checkout_query:
            await event.pre_checkout_query.answer(ok=False, error_message=notice)
