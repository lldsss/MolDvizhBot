"""Покупка игровых усилений в личном чате за Telegram Stars."""

import asyncio
import logging
import sqlite3
from html import escape
from time import time

from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandObject
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from aiogram.utils.deep_linking import create_start_link

from bot import keyboards as kb
from bot.config import PAYMENT_SUPPORT_ID
from bot.items import ITEM_DURATION, SHOP_ITEMS, ShopItem
from database import purchases

logger = logging.getLogger(__name__)
TERMS = (
    "⭐ Усиления оплачиваются в Telegram Stars и действуют 24 часа "
    "после подтверждения платежа\n"
    "Бонусы разных предметов складываются\n"
    "Минимальный перерыв между вылазками — 10 минут\n"
    "Для игры нужна подписка на обязательные каналы\n"
    "По вопросам оплаты "
    "и возврата обращайтесь к владельцу бота через /paysupport"
)


class ShopAction(CallbackData, prefix="shop"):
    action: str
    item: str = ""


class ShopDiscount(CallbackData, prefix="shop_discount"):
    item: str = ""


class DiscountEdit(StatesGroup):
    percent = State()


SHOP_BACK = ("‹ В магазин", ShopAction(action="list").pack())
DISCOUNT_BACK = ("‹ К скидкам", ShopDiscount().pack())


def _price_text(item: ShopItem, discount: int) -> str:
    price = item.price_with_discount(discount)
    if discount:
        return f"{item.price} → {price} ⭐ (−{discount}%)"
    return f"{price} ⭐"


async def show_discounts(message: Message, notice: str = "") -> None:
    discounts = await purchases.get_discounts()
    rows = [
        [(f"{item.name} — {_price_text(item, discounts.get(key, 0))}",
          ShopDiscount(item=key).pack())]
        for key, item in SHOP_ITEMS.items()
    ]
    await message.answer(
        f"{notice}<b>🏷 Скидки в магазине</b>\nВыберите предмет",
        parse_mode="HTML", reply_markup=kb.menu(*rows, [kb.HOME]),
    )


async def discount_button(
    callback: CallbackQuery, callback_data: ShopDiscount, state: FSMContext,
) -> None:
    message = callback.message
    key = callback_data.item
    if not isinstance(message, Message) or (key and key not in SHOP_ITEMS):
        await callback.answer("Откройте /admin ещё раз", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    if not key:
        await show_discounts(message)
        return
    discounts = await purchases.get_discounts()
    item = SHOP_ITEMS[key]
    await state.set_data({"item": key})
    await state.set_state(DiscountEdit.percent)
    await message.answer(
        f"<b>{item.name} — {_price_text(item, discounts.get(key, 0))}</b>\n"
        "Введите скидку в процентах от 1 до 99. Чтобы снять скидку, введите 0.",
        parse_mode="HTML", reply_markup=kb.menu([DISCOUNT_BACK]),
    )


async def enter_discount(message: Message, state: FSMContext) -> None:
    key = (await state.get_data()).get("item")
    if key not in SHOP_ITEMS:
        await state.clear()
        await show_discounts(message)
        return
    value = (message.text or "").strip()
    if not (1 <= len(value) <= 2 and value.isdecimal()):
        await message.reply("Введите целое число от 0 до 99",
                            reply_markup=kb.menu([DISCOUNT_BACK]))
        return
    percent = int(value)
    await purchases.set_discount(key, percent)
    await state.clear()
    notice = "✅ Скидка сохранена" if percent else "✅ Скидка снята"
    await show_discounts(message, notice + "\n\n")


async def show_shop(message: Message) -> None:
    if message.chat.type != ChatType.PRIVATE:
        link = await create_start_link(message.bot, "shop")
        await message.reply(
            "🛍 Магазин открывается в личном чате с ботом",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Открыть магазин", url=link)
            ]]),
        )
        return

    active, discounts = await purchases.shop_state(message.chat.id)
    rows = []
    for key, item in SHOP_ITEMS.items():
        status = "✅ действует" if key in active else _price_text(
            item, discounts.get(key, 0)
        )
        data = ShopAction(action="view", item=key).pack()
        rows.append([(f"{item.name} — {status}", data)])
    await message.answer(
        "<b>🛍 Магазин усилений</b>\nБонусы действуют 24 часа",
        parse_mode="HTML", reply_markup=kb.menu(*rows),
    )


async def shop_button(
    callback: CallbackQuery, callback_data: ShopAction
) -> None:
    message = callback.message
    user_id = callback.from_user.id
    if (
        not isinstance(message, Message)
        or message.chat.type != ChatType.PRIVATE
        or message.chat.id != user_id
    ):
        await callback.answer("Открой /buy в личке с ботом", show_alert=True)
        return
    if callback_data.action == "list":
        await callback.answer()
        await show_shop(message)
        return

    key, separator, quoted = callback_data.item.partition(".")
    item = SHOP_ITEMS.get(key)
    if not item or callback_data.action not in ("view", "invoice"):
        await callback.answer("Открой /buy ещё раз", show_alert=True)
        return

    active, discounts = await purchases.shop_state(user_id)
    expires = active.get(key, 0)
    remaining = expires - int(time())
    if remaining > 0:
        hours = (remaining + 3599) // 3600
        await callback.answer(f"Усиление уже активно (до {hours} ч)",
                              show_alert=True)
        return

    if callback_data.action == "view":
        await callback.answer()
        discount = discounts.get(key, 0)
        price = item.price_with_discount(discount)
        data = ShopAction(action="invoice", item=f"{key}.{price}").pack()
        await message.answer(
            f"<b>{item.name} — {_price_text(item, discount)}</b>\n{item.benefit}\n\n"
            f"{TERMS}",
            parse_mode="HTML",
            reply_markup=kb.menu([("Согласен, выставить счёт", data)],
                                 [SHOP_BACK]),
        )
        return

    if PAYMENT_SUPPORT_ID is None:
        await callback.answer("Оплата пока недоступна", show_alert=True)
        return
    if separator and not (quoted.isascii() and quoted.isdecimal()):
        await callback.answer("Открой /buy ещё раз", show_alert=True)
        return
    amount = int(quoted) if separator else item.price
    try:
        payload = await purchases.create_order(user_id, key, amount)
    except purchases.ShopPriceChanged:
        await callback.answer("Цена изменилась. Открой /buy ещё раз", show_alert=True)
        return
    if not payload:
        await callback.answer("Усиление уже активно", show_alert=True)
        return
    await callback.answer()
    await message.answer_invoice(
        title=item.name,
        description=f"{item.benefit}\nДействует {ITEM_DURATION // 3600} ч",
        payload=payload,
        currency="XTR",
        prices=[LabeledPrice(label=item.name, amount=amount)],
        start_parameter="shop",
    )


async def pre_checkout(query: PreCheckoutQuery) -> None:
    try:
        valid = await asyncio.wait_for(
            purchases.approve_checkout(
                query.invoice_payload, query.from_user.id, query.currency,
                query.total_amount, query.id,
            ),
            timeout=8,
        )
    except (TimeoutError, sqlite3.Error):
        logger.exception("Не удалось проверить счёт Stars")
        await query.answer(
            ok=False, error_message="Попробуй открыть /buy позже"
        )
        return
    await query.answer(
        ok=valid,
        error_message=None if valid else (
            "Счёт недействителен, усиление уже активно или оплата в процессе. "
            "Проверь /buy"
        ),
    )


async def successful_payment(message: Message) -> None:
    payment = message.successful_payment
    if payment is None or message.from_user is None:
        return
    try:
        key = await purchases.settle_order(
            payment.invoice_payload, message.from_user.id, payment.currency,
            payment.total_amount, payment.telegram_payment_charge_id,
        )
    except sqlite3.Error:
        logger.exception("Не удалось сохранить подтверждение оплаты Stars")
        key = None
    if key is None:
        logger.error("Не удалось выдать оплаченное усиление")
        await message.answer("Не удалось выдать усиление. Напиши /paysupport")
        return
    await message.answer(
        f"✅ Усиление «{SHOP_ITEMS[key].name}» действует 24 часа\n"
        "Проверить активные предметы можно в /buy"
    )


async def refunded_payment(message: Message) -> None:
    payment = message.refunded_payment
    if payment:
        await purchases.record_refund(
            payment.invoice_payload, payment.telegram_payment_charge_id,
            payment.currency, payment.total_amount,
        )


async def payment_terms(message: Message) -> None:
    await message.answer(TERMS)


async def payment_support(message: Message, command: CommandObject) -> None:
    if message.chat.type != ChatType.PRIVATE:
        await message.reply("Открой /paysupport в личном чате с ботом")
        return
    details = (command.args or "").strip()
    if not details or len(details) > 1800:
        await message.answer(
            "Опиши вопрос об оплате после /paysupport (до 1800 символов). "
            "Бот передаст текст обращения и данные твоего аккаунта владельцу"
        )
        return
    player = message.from_user
    if player is None or PAYMENT_SUPPORT_ID is None:
        await message.answer("Поддержка магазина пока недоступна")
        return
    try:
        await message.bot.send_message(
            PAYMENT_SUPPORT_ID,
            "⭐ Вопрос об оплате от "
            f'<a href="tg://user?id={player.id}">{escape(player.full_name)}</a>'
            f"\n\n{escape(details)}",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        await message.answer(
            "Не удалось отправить обращение. Попробуй позже"
        )
        return
    await message.answer("✅ Обращение отправлено владельцу бота")
