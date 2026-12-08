"""Диалог создания и изменения карточки игрового объекта."""

from html import escape
from secrets import token_hex

from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from bot.media import PHOTO_CREDITS, resolve_catalog_photo
from database import requests as rq
from database.base import OBJECT_TABLES


class Editor(StatesGroup):
    identity = State()
    parameters = State()
    photo = State()
    confirm = State()


async def begin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Editor.identity)
    await message.answer(
        "Введите категорию и название, например: roof Дом со шпилем.\n"
        "Категории: roof, ride, stalk, dig. Для изменения существующей "
        "карточки укажите её точное название.",
        reply_markup=kb.admin_cancel,
    )


async def identity(message: Message, state: FSMContext) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or parts[0] not in OBJECT_TABLES:
        await message.answer(
            "Формат: roof Название (или ride, stalk, dig).",
            reply_markup=kb.admin_cancel,
        )
        return
    category, name = parts[0], parts[1].strip()
    if not name or len(name) > 120 or not name.isprintable():
        await message.answer(
            "Название: одна строка до 120 символов.",
            reply_markup=kb.admin_cancel,
        )
        return
    previous = await rq.get_object(category, name)
    hint = "Новая карточка."
    if previous:
        hint = (
            f"Изменение карточки. Сейчас: {previous['xp']} "
            f"{previous['prim']} {previous['min_level']} "
            f"{previous['last_level']}."
        )
    await state.update_data(category=category, name=name, previous=previous)
    await state.set_state(Editor.parameters)
    await message.answer(
        f"{hint}\nВведите через пробел: очки, риск в %, "
        "минимальный и максимальный уровни. Пример: 20 30 0 4.",
        reply_markup=kb.admin_cancel,
    )


async def parameters(message: Message, state: FSMContext) -> None:
    try:
        xp, risk, low, high = map(int, (message.text or "").split())
        if not (
            1 <= xp <= 1000000
            and 0 <= risk <= 100
            and 0 <= low <= high <= 1000
        ):
            raise ValueError
    except ValueError:
        await message.answer(
            "Нужно 4 целых числа. Очки: 1–1000000, риск: 0–100, "
            "уровни: 0–1000 по возрастанию.",
            reply_markup=kb.admin_cancel,
        )
        return
    await state.update_data(xp=xp, prim=risk, min_level=low, last_level=high)
    await state.set_state(Editor.photo)
    await message.answer(
        "Пришлите фото. Введите «-», чтобы оставить текущее, "
        "или «без фото», чтобы убрать его.",
        reply_markup=kb.admin_cancel,
    )


async def photo(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    if message.photo:
        picture = message.photo[-1].file_id
    elif (message.text or "").strip() == "-":
        picture = (data["previous"] or {}).get("photo", "")
    elif (message.text or "").strip().lower() == "без фото":
        picture = ""
    else:
        await message.answer(
            "Пришлите фото, знак «-» или слова «без фото».",
            reply_markup=kb.admin_cancel,
        )
        return
    draft = {
        k: data[k] for k in ("name", "xp", "prim", "min_level", "last_level")
    }
    draft["photo"] = picture
    code = "save_object_" + token_hex(8)
    keyboard = kb.menu([("Сохранить", code)], [kb.CANCEL])
    text = (
        f"<b>🗺 {escape(draft['name'])}</b>\n/{data['category']}\n\n"
        f"🎯 Награда <b>+{draft['xp']}</b>\n"
        f"⚠️ Риск <b>{draft['prim']}%</b>\n"
        f"⭐ Уровни <b>{draft['min_level']}–{draft['last_level']}</b>\n\n"
        "Проверьте карточку и нажмите «Сохранить»."
    )
    image = await resolve_catalog_photo(picture)
    if picture and image is None:
        await message.answer(
            "Файл отсутствует. Пришлите фото или «без фото».",
            reply_markup=kb.admin_cancel,
        )
        return
    if image:
        try:
            await message.answer_photo(
                image, caption=text + PHOTO_CREDITS.get(picture, ""),
                reply_markup=keyboard, parse_mode="HTML",
            )
        except TelegramBadRequest:
            await message.answer(
                "Пришлите другое фото или «без фото».",
                reply_markup=kb.admin_cancel,
            )
            return
    else:
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await state.update_data(draft=draft, confirm_code=code)
    await state.set_state(Editor.confirm)


async def confirm(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if callback.data != data.get("confirm_code"):
        await callback.answer("Этот предпросмотр устарел.", show_alert=True)
        return
    try:
        await rq.save_object(data["category"], data["draft"], data["previous"])
    except ValueError as error:
        await state.clear()
        await callback.answer(str(error), show_alert=True)
        if isinstance(callback.message, Message):
            await begin(callback.message, state)
        return
    await state.clear()
    await callback.answer("Карточка сохранена.", show_alert=True)
