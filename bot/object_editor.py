"""Каталог и диалог создания или изменения игрового объекта."""

from html import escape
from secrets import token_hex

from aiogram.exceptions import TelegramBadRequest
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from bot.config import COLLECTIONS
from bot.media import resolve_catalog_photo
from database import requests as rq

PAGE_SIZE = 8


class ObjectPanel(CallbackData, prefix="objects"):
    action: str
    category: str = ""
    value: int = 0
    token: str = ""


class Editor(StatesGroup):
    name = State()
    parameters = State()
    photo = State()
    confirm = State()


def button(label: str, action: str, category: str = "", value: int = 0,
           token: str = "") -> tuple[str, str]:
    return label, ObjectPanel(action=action, category=category, value=value,
                              token=token).pack()


CATEGORIES = ("‹ К категориям", "admin_objects")


async def show_categories(message: Message, state: FSMContext) -> None:
    await state.clear()
    rows = [[button(label, "list", category)]
            for category, label in COLLECTIONS.items()]
    await message.answer(
        "<b>🛠 Редактор объектов</b>\nВыберите категорию",
        parse_mode="HTML", reply_markup=kb.menu(*rows, [kb.HOME]),
    )


async def show_objects(message: Message, state: FSMContext, category: str,
                       page: int = 0) -> None:
    await state.clear()
    names = await rq.browse_objects(category, page, PAGE_SIZE)
    token = token_hex(6)
    await state.set_data({"category": category, "names": names[:PAGE_SIZE],
                          "token": token})
    rows = [[button(name[:56], "edit", category, index, token)]
            for index, name in enumerate(names[:PAGE_SIZE])]
    nav = []
    if page:
        nav.append(button("‹ Назад", "list", category, page - 1))
    if len(names) > PAGE_SIZE:
        nav.append(button("Дальше ›", "list", category, page + 1))
    if nav:
        rows.append(nav)
    text = f"<b>{COLLECTIONS[category]}</b>\nСтраница {page + 1}"
    if not names:
        text += "\nЗдесь пока нет объектов"
    await message.answer(
        text, parse_mode="HTML",
        reply_markup=kb.menu(
            *rows, [button("➕ Добавить объект", "new", category)], [CATEGORIES],
        ),
    )


async def begin_new(message: Message, state: FSMContext, category: str) -> None:
    await state.clear()
    await state.set_data({"category": category})
    await state.set_state(Editor.name)
    await message.answer(
        f"<b>{COLLECTIONS[category]}</b>\nВведите название объекта",
        parse_mode="HTML",
        reply_markup=kb.menu([button("Отмена", "list", category)]),
    )


async def enter_name(message: Message, state: FSMContext) -> None:
    category = (await state.get_data())["category"]
    name = (message.text or "").strip()
    if not name or len(name) > 120 or not name.isprintable():
        await message.answer(
            "Введите название в одну строку, до 120 символов",
            reply_markup=kb.menu([button("Отмена", "list", category)]),
        )
        return
    await choose_object(message, state, category, name)


async def choose_object(message: Message, state: FSMContext,
                        category: str, name: str) -> None:
    previous = await rq.get_object(category, name)
    await state.set_data({"category": category, "name": name, "previous": previous})
    await state.set_state(Editor.parameters)
    rows = []
    if previous:
        xp, risk = previous["xp"], previous["prim"]
        low, high = previous["min_level"], previous["last_level"]
        text = f"Сейчас: {xp} очков, риск {risk}%, уровни {low}–{high}"
        token = token_hex(6)
        await state.update_data(token=token)
        rows.append([button("Оставить параметры", "params", category, token=token)])
    else:
        text = "Новый объект"
    await message.answer(
        f"<b>{escape(name)}</b>\n{text}\n\n"
        "Введите очки, риск в процентах и диапазон уровней через пробел\n"
        "Например: <code>20 30 0 4</code>",
        parse_mode="HTML",
        reply_markup=kb.menu(*rows, [button("Отмена", "list", category)]),
    )


async def enter_parameters(message: Message, state: FSMContext) -> None:
    category = (await state.get_data())["category"]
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
            "Введите 4 целых числа\n"
            "Очки: 1–1000000, риск: 0–100, уровни: 0–1000 по возрастанию",
            reply_markup=kb.menu([button("Отмена", "list", category)]),
        )
        return
    await ask_photo(message, state, xp, risk, low, high)


async def ask_photo(message: Message, state: FSMContext, xp: int, risk: int,
                    low: int, high: int) -> None:
    token = token_hex(6)
    data = await state.update_data(
        xp=xp, prim=risk, min_level=low, last_level=high, token=token
    )
    category = data["category"]
    await state.set_state(Editor.photo)
    rows = []
    if (data["previous"] or {}).get("photo"):
        rows.append([button("Оставить фото", "keep", category, token=token)])
    rows.append([button("Без фото", "skip", category, token=token)])
    await message.answer(
        "Пришлите фото объекта или выберите вариант",
        reply_markup=kb.menu(*rows, [button("Отмена", "list", category)]),
    )


async def enter_photo(message: Message, state: FSMContext) -> None:
    if message.photo:
        await preview(message, state, message.photo[-1].file_id)
    else:
        await message.answer("Пришлите фото или воспользуйтесь кнопками выше")


async def preview(message: Message, state: FSMContext, picture: str) -> None:
    data = await state.get_data()
    draft = {
        key: data[key] for key in ("name", "xp", "prim", "min_level", "last_level")
    }
    draft["photo"] = picture
    code = "save_object_" + token_hex(8)
    keyboard = kb.menu([("Сохранить", code)], [kb.CANCEL])
    text = (
        f"<b>🗺 {escape(draft['name'])}</b>\n/{data['category']}\n\n"
        f"🎯 Награда <b>+{draft['xp']}</b>\n"
        f"⚠️ Риск <b>{draft['prim']}%</b>\n"
        f"⭐ Уровни <b>{draft['min_level']}–{draft['last_level']}</b>\n\n"
        "Проверьте карточку и нажмите «Сохранить»"
    )
    image = await resolve_catalog_photo(picture)
    if image:
        try:
            await message.answer_photo(
                image, caption=text, reply_markup=keyboard, parse_mode="HTML",
            )
        except TelegramBadRequest:
            image = None
    if not image:
        if picture:
            if picture != (data["previous"] or {}).get("photo"):
                await message.answer("Пришлите другое фото или выберите «Без фото»")
                return
            text += "\nФото недоступно в предпросмотре"
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await state.update_data(draft=draft, confirm_code=code)
    await state.set_state(Editor.confirm)


async def handle_button(callback: CallbackQuery, selection: ObjectPanel,
                        state: FSMContext) -> None:
    message = callback.message
    category = selection.category
    if not isinstance(message, Message) or category not in COLLECTIONS:
        await callback.answer("Откройте редактор через /admin", show_alert=True)
        return
    action, value = selection.action, selection.value
    if action == "list" and 0 <= value <= 10**8:
        await callback.answer()
        await show_objects(message, state, category, value)
        return
    if action == "new":
        await callback.answer()
        await begin_new(message, state, category)
        return

    data = await state.get_data()
    if selection.token != data.get("token") or category != data.get("category"):
        await callback.answer("Эта кнопка устарела", show_alert=True)
        return
    step = await state.get_state()
    names = data.get("names", [])
    if action == "edit" and step is None and 0 <= value < len(names):
        await callback.answer()
        await choose_object(message, state, category, names[value])
    elif action == "params" and step == Editor.parameters.state and data["previous"]:
        await callback.answer()
        old = data["previous"]
        await ask_photo(message, state, old["xp"], old["prim"], old["min_level"],
                        old["last_level"])
    elif action in ("keep", "skip") and step == Editor.photo.state:
        await callback.answer()
        picture = (data["previous"] or {}).get("photo", "") if action == "keep" else ""
        await preview(message, state, picture)
    else:
        await callback.answer("Эта кнопка устарела", show_alert=True)


async def confirm(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if (await state.get_state() != Editor.confirm.state
            or callback.data != data.get("confirm_code")):
        await callback.answer("Этот предпросмотр устарел", show_alert=True)
        return
    category = data["category"]
    try:
        await rq.save_object(category, data["draft"], data["previous"])
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
    else:
        await callback.answer("Объект сохранён", show_alert=True)
    await state.clear()
    if isinstance(callback.message, Message):
        await show_objects(callback.message, state, category)
