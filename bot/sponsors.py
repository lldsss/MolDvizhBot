"""Инлайн-меню обязательных подписок для администратора."""

import re
from html import escape

from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from bot import keyboards as kb
from bot.config import CHANNEL_ID
from database import sponsors as records

PAGE_SIZE = 8
CHANNEL_LINK = re.compile(r"https://t\.me/(?:[A-Za-z0-9_]+|\+[A-Za-z0-9_-]+"
                          r"|joinchat/[A-Za-z0-9_-]+)")


class SponsorPanel(CallbackData, prefix="sponsors"):
    action: str
    value: int = 0


class SponsorEdit(StatesGroup):
    channel = State()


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
        lines.append("Список спонсоров пуст.")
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


async def begin(message: Message, state: FSMContext) -> None:
    await state.set_state(SponsorEdit.channel)
    await message.answer(
        "Пришлите ID, ссылку и название канала одной строкой.\n\n"
        "<code>-1001234567890 https://t.me/example Канал спонсора</code>",
        parse_mode="HTML", reply_markup=kb.admin_cancel,
    )


async def enter_channel(message: Message, state: FSMContext) -> None:
    try:
        raw_id, url, name = (message.text or "").split(maxsplit=2)
        chat_id = int(raw_id)
        name = name.strip()
        if (
            not re.fullmatch(r"-100[0-9]+", raw_id)
            or not -(2**52) < chat_id < -100
            or chat_id == CHANNEL_ID
            or not 1 <= len(name) <= 55
            or not name.isprintable()
            or len(url) > 256
            or not CHANNEL_LINK.fullmatch(url)
        ):
            raise ValueError
    except ValueError:
        await message.answer(
            "Нужны числовой ID канала спонсора, ссылка https://t.me/… "
            "и название до 55 символов.",
            reply_markup=kb.admin_cancel,
        )
        return
    await records.save_channel(chat_id, name, url)
    await state.clear()
    await message.answer("✅ Канал сохранён.")
    await show(message)
