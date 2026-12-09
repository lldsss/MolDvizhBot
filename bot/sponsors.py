"""Инлайн-меню обязательных подписок для администратора."""

import asyncio
import logging
import re
from collections import OrderedDict
from html import escape
from secrets import token_hex
from time import monotonic

from aiogram import Bot
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, ChatMemberRestricted, InlineKeyboardButton,
    InlineKeyboardMarkup, Message,
)

from bot import keyboards as kb
from bot.config import CHANNEL_ID, CHANNEL_NAME, CHANNEL_URL
from database import sponsors as records

PAGE_SIZE = 8
SUBSCRIPTION_TTL = 10 * 60
SUBSCRIPTION_CACHE_SIZE = 30_000
_subscriptions: OrderedDict[tuple[Bot, int, int], float] = OrderedDict()
logger = logging.getLogger(__name__)
CHANNEL_LINK = re.compile(r"https://t\.me/(?:[A-Za-z0-9_]+|\+[A-Za-z0-9_-]+"
                          r"|joinchat/[A-Za-z0-9_-]+)")
PUBLIC_CHANNEL = re.compile(r"(?:@|https://t\.me/(?:s/)?)([A-Za-z0-9_]{1,32})",
                            re.IGNORECASE)

Channel = tuple[int, str, str]


class RecheckSubscription(CallbackData, prefix="sponsor_recheck"):
    user_id: int


async def required_channels() -> list[Channel]:
    channels = [(CHANNEL_ID, CHANNEL_NAME, CHANNEL_URL)]
    channels.extend(channel for channel in await records.list_channels()
                    if channel[0] != CHANNEL_ID)
    return channels


def subscribe_buttons(channels: list[Channel], user_id: int) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=name, url=url)]
            for _, name, url in channels[:99]]
    rows.append([InlineKeyboardButton(
        text="Проверить подписку",
        callback_data=RecheckSubscription(user_id=user_id).pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _is_subscribed(
    bot: Bot, channel_id: int, user_id: int, refresh: bool,
) -> bool | None:
    key = (bot, channel_id, user_id)
    if not refresh and _subscriptions.get(key, 0) > monotonic():
        _subscriptions.move_to_end(key)
        return True
    _subscriptions.pop(key, None)
    try:
        member = await bot.get_chat_member(channel_id, user_id)
    except TelegramAPIError as error:
        logger.warning("Канал %s: сбой проверки подписки (%s)",
                       channel_id, type(error).__name__)
        return None
    if (
        member.status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED)
        or (isinstance(member, ChatMemberRestricted) and not member.is_member)
    ):
        _subscriptions.pop(key, None)
        return False
    _subscriptions[key] = monotonic() + SUBSCRIPTION_TTL
    _subscriptions.move_to_end(key)
    if len(_subscriptions) > SUBSCRIPTION_CACHE_SIZE:
        _subscriptions.popitem(last=False)
    return True


async def check_subscriptions(
    bot: Bot, user_id: int, *, refresh: bool = False,
) -> tuple[list[Channel], bool]:
    channels = await required_channels()
    statuses = await asyncio.gather(*(
        _is_subscribed(bot, channel[0], user_id, refresh) for channel in channels
    ))
    missing = [channel for channel, status in zip(channels, statuses)
               if status is False]
    return missing, None in statuses


class SponsorPanel(CallbackData, prefix="sponsors"):
    action: str
    value: int = 0


class SponsorEdit(StatesGroup):
    public = State()
    channel_id = State()
    link = State()
    title = State()
    confirm = State()


SPONSORS = ("‹ К каналам", SponsorPanel(action="list").pack())
SPONSOR_BACK = kb.menu([SPONSORS])
CHOOSE_METHOD = kb.menu(
    [("По @username или ссылке", SponsorPanel(action="public").pack())],
    [("По ID канала", SponsorPanel(action="id").pack())],
    [SPONSORS],
)


async def show(message: Message, page: int = 0) -> None:
    channels = await records.list_channels()
    page = max(0, min(page, (len(channels) - 1) // PAGE_SIZE))
    first = page * PAGE_SIZE
    lines = ["<b>📣 Каналы спонсоров</b>", ""]
    rows = []
    for channel_id, name, url in channels[first:first + PAGE_SIZE]:
        lines.append(f'<a href="{escape(url)}">{escape(name)}</a>')
        data = SponsorPanel(action="remove", value=channel_id).pack()
        rows.append([(f"Удалить «{name}»", data)])
    if not channels:
        lines.append("Список спонсоров пуст")
    nav = []
    if page:
        previous = SponsorPanel(action="list", value=page - 1).pack()
        nav.append(("‹ Назад", previous))
    if first + PAGE_SIZE < len(channels):
        following = SponsorPanel(action="list", value=page + 1).pack()
        nav.append(("Дальше ›", following))
    if nav:
        rows.append(nav)
    rows.extend([[("➕ Добавить или обновить",
                   SponsorPanel(action="add").pack())], [kb.HOME]])
    await message.answer("\n".join(lines), reply_markup=kb.menu(*rows),
                         parse_mode="HTML", disable_web_page_preview=True)


async def begin(message: Message) -> None:
    await message.answer("Как добавить канал спонсора?", reply_markup=CHOOSE_METHOD)


async def choose_method(message: Message, state: FSMContext, action: str) -> None:
    if action == "public":
        await state.set_state(SponsorEdit.public)
        prompt = "Пришлите @username или публичную ссылку канала"
    else:
        await state.set_state(SponsorEdit.channel_id)
        prompt = "Пришлите ID канала, например <code>-1001234567890</code>"
    await message.answer(prompt, parse_mode="HTML", reply_markup=CHOOSE_METHOD)


def valid_id(chat_id: int) -> bool:
    return -(2**52) < chat_id < -100 and chat_id != CHANNEL_ID


async def enter_public(message: Message, state: FSMContext) -> None:
    match = PUBLIC_CHANNEL.fullmatch((message.text or "").strip().rstrip("/"))
    if not match:
        await message.answer("Пришлите @username или публичную ссылку вида https://t.me/example",
                             reply_markup=CHOOSE_METHOD)
        return
    username = match[1]
    try:
        channel = await message.bot.get_chat(f"@{username}")
    except TelegramAPIError:
        await message.answer("Канал недоступен. Проверьте ссылку и права бота",
                             reply_markup=CHOOSE_METHOD)
        return
    if channel.type != ChatType.CHANNEL or not valid_id(channel.id):
        await message.answer("Укажите канал спонсора", reply_markup=CHOOSE_METHOD)
        return
    title = " ".join((channel.title or "").split())[:55] or username
    await preview(
        message, state, channel.id, title,
        f"https://t.me/{channel.username or username}",
    )


async def enter_id(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    if not re.fullmatch(r"-100[0-9]{1,14}", value) or not valid_id(int(value)):
        await message.answer("Проверьте числовой ID канала спонсора",
                             reply_markup=CHOOSE_METHOD)
        return
    await state.update_data(chat_id=int(value))
    await state.set_state(SponsorEdit.link)
    await message.answer("Пришлите ссылку на канал или приглашение вида https://t.me/+…",
                         reply_markup=SPONSOR_BACK)


async def enter_link(message: Message, state: FSMContext) -> None:
    url = (message.text or "").strip()
    if len(url) > 256 or not CHANNEL_LINK.fullmatch(url):
        await message.answer("Пришлите ссылку в формате https://t.me/…",
                             reply_markup=SPONSOR_BACK)
        return
    await state.update_data(url=url)
    await state.set_state(SponsorEdit.title)
    await message.answer("Введите название для кнопки подписки, до 55 символов",
                         reply_markup=SPONSOR_BACK)


async def enter_title(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not 1 <= len(name) <= 55 or not name.isprintable():
        await message.answer("Название должно занимать одну строку, до 55 символов",
                             reply_markup=SPONSOR_BACK)
        return
    data = await state.get_data()
    await preview(message, state, data["chat_id"], name, data["url"])


async def preview(message: Message, state: FSMContext, chat_id: int,
                  name: str, url: str) -> None:
    token = "sponsor_save_" + token_hex(8)
    await state.set_data({"chat_id": chat_id, "name": name, "url": url,
                          "token": token})
    await state.set_state(SponsorEdit.confirm)
    await message.answer(
        f'<b>Канал спонсора</b>\n<a href="{escape(url)}">{escape(name)}</a>\n'
        f'ID: <code>{chat_id}</code>\n\nПодтвердите добавление канала',
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=kb.menu([("Сохранить канал", token)], [SPONSORS]),
    )


async def confirm(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if (await state.get_state() != SponsorEdit.confirm.state
            or callback.data != data.get("token")):
        await callback.answer("Это подтверждение устарело", show_alert=True)
        return
    await records.save_channel(data["chat_id"], data["name"], data["url"])
    _subscriptions.clear()
    await state.clear()
    await callback.answer("Канал сохранён", show_alert=True)
    if isinstance(callback.message, Message):
        await show(callback.message)


async def remove(channel_id: int) -> None:
    await records.delete_channel(channel_id)
    _subscriptions.clear()
