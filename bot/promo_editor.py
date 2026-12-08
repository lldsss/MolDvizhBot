"""Пошаговое создание и подтверждение удаления промокодов."""

from html import escape
from secrets import token_hex

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from database import requests as rq


class Promo(StatesGroup):
    code = State()
    activations = State()
    xp = State()
    create = State()
    delete = State()


async def begin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Promo.code)
    await message.answer(
        "🎟 Шаг 1 из 3\nВведите промокод одним словом, например BONUS.",
        reply_markup=kb.promo_back,
    )


async def enter_code(message: Message, state: FSMContext) -> None:
    try:
        code = rq.normalize_promo_code(message.text or "")
    except ValueError:
        await message.answer("Введите от 1 до 128 символов без пробелов.",
                             reply_markup=kb.promo_back)
        return
    await state.update_data(code=code)
    await state.set_state(Promo.activations)
    await message.answer(
        "👥 Шаг 2 из 3\nСколько игроков смогут активировать код? "
        "Выберите число или введите своё.",
        reply_markup=kb.menu(
            [(str(n), f"promo_limit_{n}") for n in (1, 10, 50)],
            [kb.PROMOS],
        ),
    )


async def set_number(message: Message, state: FSMContext, value: str) -> None:
    is_limit = await state.get_state() == Promo.activations.state
    minimum = 1 if is_limit else -rq.MAX_INPUT_NUMBER
    try:
        number = int(value)
        if not minimum <= number <= rq.MAX_INPUT_NUMBER:
            raise ValueError
    except ValueError:
        await message.answer(
            f"Введите целое число от {minimum} до {rq.MAX_INPUT_NUMBER}.",
            reply_markup=kb.promo_back,
        )
        return

    if is_limit:
        await state.update_data(activations=number)
        await state.set_state(Promo.xp)
        await message.answer(
            "🎯 Шаг 3 из 3\nСколько очков даёт код?\n"
            "Выберите число или введите своё.",
            reply_markup=kb.menu(
                [(str(n), f"promo_xp_{n}") for n in (10, 50, 100)],
                [kb.PROMOS],
            ),
        )
        return

    data = await state.update_data(xp=number)
    await ask_confirmation(
        message, state, Promo.create, "Создать промокод",
        f"Код <code>{escape(data['code'])}</code>\n"
        f"Активаций: {data['activations']}\nОчки: {number:+d}",
    )


async def enter_number(message: Message, state: FSMContext) -> None:
    await set_number(message, state, message.text or "")


async def ask_confirmation(message: Message, state: FSMContext, step: State,
                           button: str, prompt: str) -> None:
    callback_data = "promo_confirm_" + token_hex(8)
    await state.update_data(confirmation=callback_data)
    await state.set_state(step)
    await message.answer(
        prompt, parse_mode="HTML",
        reply_markup=kb.menu([(button, callback_data)], [kb.PROMOS]),
    )


async def ask_delete(message: Message, state: FSMContext) -> None:
    await state.clear()
    await ask_confirmation(
        message, state, Promo.delete, "Удалить все коды",
        "Удалить все промокоды? Игроки больше не смогут их активировать.",
    )


async def handle_button(callback: CallbackQuery, state: FSMContext) -> None:
    message = callback.message
    if not isinstance(message, Message):
        await callback.answer("Откройте /admin ещё раз.", show_alert=True)
        return
    action = callback.data or ""
    if action in ("promo_new", "promo_delete"):
        await callback.answer()
        if action == "promo_new":
            await begin(message, state)
        else:
            await ask_delete(message, state)
        return

    step = await state.get_state()
    if ((step == Promo.activations.state and action.startswith("promo_limit_"))
            or (step == Promo.xp.state and action.startswith("promo_xp_"))):
        await callback.answer()
        await set_number(message, state, action.rsplit("_", 1)[-1])
        return

    data = await state.get_data()
    if (action != data.get("confirmation")
            or step not in (Promo.create.state, Promo.delete.state)):
        await callback.answer("Эта кнопка устарела.", show_alert=True)
        return
    if step == Promo.delete.state:
        result = await rq.delete_all_promo()
    else:
        result = await rq.add_promo(data["code"], data["xp"],
                                    data["activations"])
    await state.clear()
    await callback.answer()
    await message.edit_text(result, parse_mode="HTML",
                            reply_markup=kb.promo_panel)
