"""Карточка группового парада и кнопки набора."""

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from html import escape
from typing import Literal
from weakref import WeakValueDictionary

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter,
)
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Message, ReplyParameters,
)

from bot.config import COLLECTIONS, PARADE_COOLDOWN_SECONDS
from bot.media import (
    CATEGORY_PHOTO_NOTE, VOKZAL_CREDIT, catalog_photo_choices,
    reply_with_catalog_photo, resolve_catalog_photo,
)
from database import parades, requests

logger = logging.getLogger(__name__)
MOSCOW = timezone(timedelta(hours=3))

# Сохраняем порядок правок одной карточки, даже если на неё нажали одновременно.
_card_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()


class ParadeButton(CallbackData, prefix="parad"):
    action: Literal["join", "start", "leave", "cancel"]
    parade_id: int


async def card(parade: parades.Parade) -> tuple[str, InlineKeyboardMarkup | None]:
    count = len(parade.members)
    lines = [
        f"<b>🎉 Парад · {escape(parade.object_name)}</b>",
        f"{COLLECTIONS[parade.category]} · Участники: {count}/{parades.MAX_PLAYERS}",
    ]
    if parade.result_xp == 0:
        reason = ("Организатор отменил парад." if parade.cancelled_by_owner
                  else "За час не набралось двух участников. Парад отменён.")
        lines.extend(["", reason, "Очки и КД не изменились."])
        return "\n".join(lines), None
    cooldown = f"⏳ КД после участия: {PARADE_COOLDOWN_SECONDS // 3600} ч."
    if parade.result_xp is not None:
        outcome = "Парад удался!" if parade.result_xp > 0 else "Парад не удался"
        lines.extend(["", f"<b>{outcome}</b>",
                      f"Каждому участнику: {parade.result_xp:+d} очков", cooldown])
        return "\n".join(lines), None

    profiles = await parades.member_profiles(parade.id)
    names = []
    for user_id, name, username in profiles:
        label = f"@{username}" if username else " ".join((name or str(user_id)).split())
        # Оставляем место в подписи к фото даже для 15 длинных имён с эмодзи.
        encoded = label.encode("utf-16-le")
        if len(encoded) > 48:
            label = encoded[:46].decode("utf-16-le", errors="ignore") + "…"
        names.append(escape(label))
    if names:
        lines.extend(["", f"Организатор: <b>{names[0]}</b>"])
        if len(names) > 1:
            lines.append("Состав: " + ", ".join(names[1:]))

    if parade.result_at is not None:
        end = datetime.fromtimestamp(parade.result_at, MOSCOW)
        lines.extend(["", "<b>🚶 Парад идёт</b>", f"Результат в {end:%H:%M:%S} МСК."])
        return "\n".join(lines), None

    if count < parades.MIN_PLAYERS:
        lines.extend(["", "Для старта нужен ещё один игрок.", "При двух участниках:"])
    else:
        lines.extend(["", "При текущем составе:"])
    lines.extend([
        f"Риск неудачи — {parade.risk}%",
        f"Каждому: +{parade.reward} при успехе, −{parade.penalty} при неудаче.",
        "",
        cooldown,
        "Организатор может начать раньше. Автостарт через час после /parad "
        f"— {datetime.fromtimestamp(parade.deadline, MOSCOW):%H:%M} МСК.",
    ])
    buttons = []
    if count < parades.MAX_PLAYERS:
        buttons.append([InlineKeyboardButton(
            text="Пойти на парад",
            callback_data=ParadeButton(action="join", parade_id=parade.id).pack(),
        )])
    if count >= parades.MIN_PLAYERS:
        buttons.append([InlineKeyboardButton(
            text="Начать парад",
            callback_data=ParadeButton(action="start", parade_id=parade.id).pack(),
        )])
    buttons.append([
        InlineKeyboardButton(text="Выйти", callback_data=ParadeButton(
            action="leave", parade_id=parade.id).pack()),
        InlineKeyboardButton(text="Отменить парад", callback_data=ParadeButton(
            action="cancel", parade_id=parade.id).pack()),
    ])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=buttons)


def _photo_suffix(message: Message) -> str | None:
    if message.photo:
        caption = message.caption or ""
        if caption.endswith(CATEGORY_PHOTO_NOTE):
            return CATEGORY_PHOTO_NOTE
        return VOKZAL_CREDIT if "Никонико962" in caption else ""
    return None


async def publish(message: Message, parade: parades.Parade) -> None:
    text, keyboard = await card(parade)
    obj = await requests.get_object(parade.category, parade.object_name)
    sent = await reply_with_catalog_photo(
        message, obj["photo"] if obj else None, text,
        category=parade.category, name=parade.object_name, keyboard=keyboard, category_fallback=True,
    )
    if not sent:
        sent = await message.reply(text, parse_mode="HTML", reply_markup=keyboard)
    if isinstance(sent, Message):
        await parades.bind_card(parade.id, sent.message_id, _photo_suffix(sent))


async def handle_button(
    callback: CallbackQuery, data: ParadeButton, message: Message,
) -> None:
    player = callback.from_user
    async with _card_locks.setdefault(data.parade_id, asyncio.Lock()):
        parade, notice = await parades.participate(
            data.parade_id, message.chat.id, player.id, player.full_name, data.action, player.username,
        )
        try:
            await callback.answer(notice)
        finally:
            # Даже если ответ на нажатие просрочен, показываем записанный итог.
            if parade is not None:
                suffix = _photo_suffix(message)
                await parades.bind_card(parade.id, message.message_id, suffix)
                await edit_card(message.bot, message.chat.id, message.message_id, parade, suffix)
                # Итог с упоминаниями публикует таймер отдельным сообщением.
                if parade.result_xp == 0 or (parade.result_at is not None and parade.result_xp is None):
                    await parades.mark_notified(parade)


async def edit_card(
    bot: Bot, chat_id: int, card_id: int, parade: parades.Parade, suffix: str | None,
) -> None:
    text, keyboard = await card(parade)
    options = dict(chat_id=chat_id, message_id=card_id, reply_markup=keyboard,
                   parse_mode="HTML")
    try:
        if suffix is None:
            obj = await requests.get_object(parade.category, parade.object_name)
            for source, note in catalog_photo_choices(
                obj["photo"] if obj else None, parade.category, parade.object_name,
                category_fallback=True,
            ):
                photo = await resolve_catalog_photo(source)
                if photo is None:
                    continue
                try:
                    await bot.edit_message_media(
                        chat_id=chat_id, message_id=card_id, reply_markup=keyboard,
                        media=InputMediaPhoto(media=photo, caption=text + note, parse_mode="HTML"),
                    )
                except TelegramBadRequest as error:
                    if "message is not modified" not in error.message:
                        continue
                await parades.bind_card(parade.id, card_id, note)
                return
            await bot.edit_message_text(text=text, **options)
        else:
            await bot.edit_message_caption(caption=text + suffix, **options)
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


async def finish_due(bot: Bot) -> None:
    for parade_id in await parades.due_ids():
        async with _card_locks.setdefault(parade_id, asyncio.Lock()):
            result = await parades.finish_due(parade_id)
            if result is None:
                continue
            parade, chat_id, command_id, card_id, suffix = result
            try:
                await _announce(bot, parade, chat_id, command_id, card_id, suffix)
            except TelegramForbiddenError:
                logger.warning("Чат парада %s больше недоступен", parade_id)
            except TelegramRetryAfter as error:
                await asyncio.sleep(error.retry_after)
                continue
            except TelegramAPIError:
                logger.warning("Не удалось показать итог парада %s", parade_id)
                continue
            await parades.mark_notified(parade)


async def _announce(bot, parade, chat_id, command_id, card_id, suffix):
    if card_id is not None:
        try:
            await edit_card(bot, chat_id, card_id, parade, suffix)
        except TelegramBadRequest as error:
            if not any(reason in error.message.lower() for reason in (
                "message to edit not found", "message can't be edited",
            )):
                raise
            card_id = None
        else:
            if not parade.result_xp:
                return

    text, _ = await card(parade)
    if parade.result_xp:
        mentions = []
        for user_id, name, username in await parades.member_profiles(parade.id):
            label = f"@{username}" if username else (name or f"Игрок {user_id}")
            # Ссылка адресована участнику и при смене или удалении username.
            mentions.append(f'<a href="tg://user?id={user_id}">{escape(label)}</a>')
        text += "\n\nУчастники: " + ", ".join(mentions)
    await bot.send_message(
        chat_id, text, parse_mode="HTML",
        reply_parameters=ReplyParameters(
            message_id=card_id or command_id, allow_sending_without_reply=True,
        ),
    )


async def run_timer(bot: Bot) -> None:
    while True:
        try:
            await finish_due(bot)
        except sqlite3.Error:
            logger.exception("Не удалось проверить сроки парадов")
        await asyncio.sleep(3)
