"""Объявления администратора и рассылка сообщений в игровые группы."""

import asyncio
import logging
from datetime import datetime
from secrets import token_hex

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramMigrateToChat,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from bot.config import MOSCOW
from database import requests as rq

logger = logging.getLogger(__name__)
# Оставляем место для заголовка и пометки о предпросмотре.
MAX_TEXT = 4000


class Announcement(StatesGroup):
    text = State()
    confirm = State()


def format_announcement(body: str) -> str:
    return f"📢 Объявление от {datetime.now(MOSCOW):%d.%m.%Y %H:%M}\n{body}"


async def send_message_to_all_chats(
    text: str, bot: Bot, *, parse_mode: str | None = "HTML",
) -> tuple[int, int]:
    sent = failed = 0
    for chat_id in await rq.all_chats_ids():
        if chat_id >= 0:
            continue
        for attempt in range(2):
            try:
                await bot.send_message(chat_id, text, parse_mode=parse_mode)
            except TelegramRetryAfter as error:
                if attempt == 0:
                    await asyncio.sleep(error.retry_after)
                    continue
                logger.warning("Telegram отложил рассылку повторно")
            except (
                TelegramForbiddenError,
                TelegramMigrateToChat,
                TelegramNotFound,
            ):
                await rq.delete_chat(chat_id)
            except TelegramAPIError as error:
                logger.warning("Ошибка рассылки (%s)", type(error).__name__)
            else:
                sent += 1
                break
            failed += 1
            break
    return sent, failed


async def enter_text(message: Message, state: FSMContext) -> None:
    body = (message.text or "").strip()
    if not 1 <= len(body) <= MAX_TEXT:
        await message.answer(
            f"Пришлите текст объявления от 1 до {MAX_TEXT} символов.",
            reply_markup=kb.admin_cancel,
        )
        return

    code = "announce_send_" + token_hex(8)
    await message.answer(
        "Предпросмотр · время обновится при отправке\n\n"
        + format_announcement(body),
        parse_mode=None,
        reply_markup=kb.menu(
            [("📢 Отправить во все группы", code)],
            [("✏️ Изменить", "admin_announcement"), kb.CANCEL],
        ),
    )
    await state.set_data({"body": body, "code": code})
    await state.set_state(Announcement.confirm)


async def handle_button(callback: CallbackQuery, state: FSMContext) -> None:
    message = callback.message
    if not isinstance(message, Message):
        await callback.answer("Откройте /admin ещё раз", show_alert=True)
        return
    if callback.data == "admin_announcement":
        await callback.answer()
        await state.clear()
        await state.set_state(Announcement.text)
        await message.edit_text(
            "📢 Объявление\n\nОтправьте текст одним сообщением. "
            "Перед рассылкой во все группы вы увидите предпросмотр.",
            reply_markup=kb.admin_cancel,
        )
        return

    data = await state.get_data()
    if (await state.get_state() != Announcement.confirm.state
            or callback.data != data.get("code")):
        await callback.answer("Этот предпросмотр устарел", show_alert=True)
        return

    # Повторное нажатие не должно запустить вторую рассылку.
    await state.clear()
    await callback.answer("Рассылка началась")
    text = format_announcement(data["body"])
    sent, failed = await send_message_to_all_chats(
        text, callback.bot, parse_mode=None,
    )
    report = (
        f"📢 Рассылка завершена\nУспешных отправок: {sent}\n"
        f"Не удалось отправить: {failed}"
        if sent or failed else "Бот пока не знает ни одной группы."
    )
    await message.edit_text(report, reply_markup=kb.menu([kb.HOME]))
