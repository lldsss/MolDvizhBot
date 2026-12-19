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
TYPES = tuple(COLLECTIONS)
FIELDS = {
    "xp": ("Награда", 1, 1_000_000),
    "prim": ("Риск, %", 0, 100),
    "min_level": ("Мин. уровень", 0, 1000),
    "last_level": ("Макс. уровень", 0, 1000),
}
STEPS = (-10, -1, 1, 10)


class ObjectPanel(CallbackData, prefix="objects"):
    action: str
    category: str = ""
    value: int = 0
    token: str = ""


class Editor(StatesGroup):
    search = State()
    name = State()
    parameters = State()
    field = State()
    rename = State()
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


async def show_objects(
    message: Message, state: FSMContext, category: str, page: int = 0,
    *, query: str = "", edit: bool = False,
) -> None:
    await state.clear()
    names = await rq.browse_objects(category, page, PAGE_SIZE, query)
    token = token_hex(6)
    await state.set_data({"category": category, "names": names[:PAGE_SIZE],
                          "token": token, "query": query})
    rows = [[button(name[:56], "edit", category, index, token)]
            for index, name in enumerate(names[:PAGE_SIZE])]
    nav = []
    if page:
        nav.append(button("‹ Назад", "page", category, page - 1, token))
    if len(names) > PAGE_SIZE:
        nav.append(button("Дальше ›", "page", category, page + 1, token))
    if nav:
        rows.append(nav)
    text = f"<b>{COLLECTIONS[category]}</b>\nСтраница {page + 1}"
    if query:
        text += f"\nПоиск по названию «{escape(query)}»"
        rows.append([button("Все объекты", "list", category)])
    if not names:
        text += "\nОбъекты не найдены"
    rows.append([button("🔎 Найти объект", "search", category, token=token)])
    send = message.edit_text if edit else message.answer
    await send(
        text, parse_mode="HTML",
        reply_markup=kb.menu(
            *rows, [button("➕ Добавить объект", "new", category)], [CATEGORIES],
        ),
    )


async def enter_search(message: Message, state: FSMContext) -> None:
    query = (message.text or "").strip()
    if not query or len(query) > 120 or not query.isprintable():
        await message.answer("Введите часть названия в одну строку, до 120 символов")
        return
    category = (await state.get_data())["category"]
    await show_objects(message, state, category, query=query)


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
    if await state.get_state() == Editor.rename.state:
        await state.update_data(name=name)
        await show_card(message, state)
    else:
        await choose_object(message, state, category, name)


async def choose_object(message: Message, state: FSMContext,
                        category: str, name: str) -> None:
    previous = await rq.get_object(category, name)
    await state.set_data({
        "category": category, "source": category, "name": name,
        "previous": previous, **(previous or {}),
    })
    if previous:
        await show_card(message, state)
        return
    await state.set_state(Editor.parameters)
    await message.answer(
        f"<b>{escape(name)}</b>\nНовый объект /{category}\n\n"
        "Введите очки, риск в процентах и диапазон уровней через пробел\n"
        "Например: <code>20 30 0 4</code>",
        parse_mode="HTML",
        reply_markup=kb.menu([button("Отмена", "list", category)]),
    )


async def show_card(message: Message, state: FSMContext, *, edit=False) -> None:
    data = await state.update_data(token=token_hex(6))
    await state.set_state(Editor.parameters)
    category = data["category"]

    def key(label: str, action: str, value: int = 0):
        return button(label, action, category, value, data["token"])

    types = [
        key(("✓ " if item == category else "") + "/" + item, "type", index)
        for index, item in enumerate(TYPES)
    ]
    fields = [
        key(f"{label} · {data[field]}", "field", index)
        for index, (field, (label, _, _)) in enumerate(FIELDS.items())
    ]
    send = message.edit_text if edit and not message.photo else message.answer
    await send(
        f"<b>{escape(data['name'])}</b>\n{COLLECTIONS[category]} /{category}\n\n"
        "Выберите тип или параметр. Можно отправить сразу четыре числа "
        "в порядке «очки риск мин. макс.».\n"
        "Изменения вступят в силу после сохранения.",
        parse_mode="HTML",
        reply_markup=kb.menu(
            types, fields[:2], fields[2:],
            [key("✏️ Название", "rename"), key("📷 Фото", "photo")],
            [key("Предпросмотр", "preview")],
            [button("Отмена", "list", data["source"])],
        ),
    )


def bounds(data: dict, field: str) -> tuple[int, int]:
    _, low, high = FIELDS[field]
    if field == "min_level":
        high = data["last_level"]
    if field == "last_level":
        low = data["min_level"]
    return low, high


async def show_field(message: Message, state: FSMContext, field: str) -> None:
    data = await state.update_data(field=field, token=token_hex(6))
    await state.set_state(Editor.field)
    low, high = bounds(data, field)
    value = data[field]
    steps = [
        button(f"{step:+}", "adjust", data["category"], step, data["token"])
        for step in STEPS if low <= value + step <= high
    ]
    rows = [steps] if steps else []
    rows.append([button("Готово", "back", data["category"], token=data["token"])])
    await message.edit_text(
        f"<b>{escape(data['name'])}</b>\n{FIELDS[field][0]} — <b>{value}</b>\n"
        f"Нажимайте кнопки или отправьте целое число от {low} до {high}.",
        parse_mode="HTML", reply_markup=kb.menu(*rows),
    )


async def enter_field(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    field = data["field"]
    low, high = bounds(data, field)
    try:
        value = int(message.text or "")
        if not low <= value <= high:
            raise ValueError
    except ValueError:
        await message.answer(f"Введите целое число от {low} до {high}")
        return
    await state.update_data({field: value})
    await show_card(message, state)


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
    if data.get("photo"):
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
    token = token_hex(6)
    keyboard = kb.menu(
        [("Сохранить", code)], [kb.CANCEL],
        [button("‹ Изменить", "back", data["category"], token=token)],
    )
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
    await state.update_data(
        draft=draft, photo=picture, confirm_code=code, token=token,
    )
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
    if action == "search" and step is None:
        await callback.answer()
        await state.set_state(Editor.search)
        await message.edit_text(
            "Введите название объекта или его часть",
            reply_markup=kb.menu([button("Отмена", "list", category)]),
        )
    elif action == "page" and step is None and 0 <= value <= 10**8:
        await callback.answer()
        await show_objects(message, state, category, value, query=data["query"], edit=True)
    elif action == "edit" and step is None and 0 <= value < len(names):
        await callback.answer()
        await choose_object(message, state, category, names[value])
    elif action == "back" and step in (
        Editor.field.state, Editor.rename.state, Editor.confirm.state,
    ):
        await callback.answer()
        await show_card(message, state, edit=True)
    elif step == Editor.parameters.state and "photo" in data:
        await edit_card(callback, message, state, data, selection)
    elif action == "adjust" and step == Editor.field.state and value in STEPS:
        field = data["field"]
        low, high = bounds(data, field)
        updated = data[field] + value
        if not low <= updated <= high:
            await callback.answer("Значение вне диапазона")
            return
        await callback.answer()
        await state.update_data({field: updated})
        await show_field(message, state, field)
    elif action in ("keep", "skip") and step == Editor.photo.state:
        await callback.answer()
        picture = data.get("photo", "") if action == "keep" else ""
        await preview(message, state, picture)
    else:
        await callback.answer("Эта кнопка устарела", show_alert=True)


async def edit_card(
    callback: CallbackQuery, message: Message, state: FSMContext,
    data: dict, selection: ObjectPanel,
) -> None:
    action, value = selection.action, selection.value
    if action == "type" and 0 <= value < len(TYPES):
        category = TYPES[value]
        if category == data["category"]:
            await callback.answer("Этот тип уже выбран")
            return
        await callback.answer()
        await state.update_data(category=category)
        await show_card(message, state, edit=True)
    elif action == "field" and 0 <= value < len(FIELDS):
        await callback.answer()
        await show_field(message, state, tuple(FIELDS)[value])
    elif action == "rename":
        await callback.answer()
        token = token_hex(6)
        await state.update_data(token=token)
        await state.set_state(Editor.rename)
        await message.edit_text(
            "Введите новое название объекта",
            reply_markup=kb.menu([
                button("‹ Назад", "back", data["category"], token=token)
            ]),
        )
    elif action == "photo":
        await callback.answer()
        await ask_photo(message, state, *(data[key] for key in FIELDS))
    elif action == "preview":
        await callback.answer()
        await preview(message, state, data["photo"])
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
        await rq.save_object(
            category, data["draft"], data["previous"], source=data["source"]
        )
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return
    else:
        await callback.answer("Объект сохранён", show_alert=True)
    await state.clear()
    if isinstance(callback.message, Message):
        await show_objects(callback.message, state, category)
