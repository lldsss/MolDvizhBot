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
from bot.items import ITEM_DURATION, SHOP_ITEMS
from database import purchases

logger = logging.getLogger(__name__)
TERMS = (
    "⭐ Усиления оплачиваются в Telegram Stars и действуют 24 часа "
    "после подтверждения платежа. Бонусы разных предметов складываются. "
    "Минимальный перерыв между ходами — 10 минут. "
    "Для игры нужна подписка на обязательные каналы. По вопросам оплаты "
    "и возврата обращайтесь к владельцу бота через /paysupport."
)


class ShopAction(CallbackData, prefix="shop"):
    action: str
    item: str = ""


SHOP_BACK = ("‹ В магазин", ShopAction(action="list").pack())


async def show_shop(message: Message) -> None:
    if message.chat.type != ChatType.PRIVATE:
        link = await create_start_link(message.bot, "shop")
        await message.reply(
            "🛍 Магазин открывается в личном чате с ботом.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="Открыть магазин", url=link)
            ]]),
        )
        return

    active = await purchases.get_active_items(message.chat.id)
    rows = []
    for key, item in SHOP_ITEMS.items():
        status = "✅ действует" if key in active else f"{item.price} ⭐"
        data = ShopAction(action="view", item=key).pack()
        rows.append([(f"{item.name} — {status}", data)])
    await message.answer(
        "<b>🛍 Магазин усилений</b>\nБонусы действуют 24 часа.",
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
        await callback.answer("Открой /buy в личке с ботом.", show_alert=True)
        return
    if callback_data.action == "list":
        await callback.answer()
        await show_shop(message)
        return

    key = callback_data.item
    item = SHOP_ITEMS.get(key)
    if not item or callback_data.action not in ("view", "invoice"):
        await callback.answer("Открой /buy ещё раз.", show_alert=True)
        return

    expires = (await purchases.get_active_items(user_id)).get(key, 0)
    remaining = expires - int(time())
    if remaining > 0:
        hours = (remaining + 3599) // 3600
        await callback.answer(f"Усиление уже активно (до {hours} ч).",
                              show_alert=True)
        return

    if callback_data.action == "view":
        await callback.answer()
        data = ShopAction(action="invoice", item=key).pack()
        await message.answer(
            f"<b>{item.name} — {item.price} ⭐</b>\n{item.benefit}\n\n"
            f"{TERMS}",
            parse_mode="HTML",
            reply_markup=kb.menu([("Согласен, выставить счёт", data)],
                                 [SHOP_BACK]),
        )
        return

    if PAYMENT_SUPPORT_ID is None:
        await callback.answer("Оплата пока недоступна.", show_alert=True)
        return
    payload = await purchases.create_order(user_id, key)
    if not payload:
        await callback.answer("Усиление уже активно.", show_alert=True)
        return
    await callback.answer()
    await message.answer_invoice(
        title=item.name,
        description=f"{item.benefit}. Действует {ITEM_DURATION // 3600} ч.",
        payload=payload,
        currency="XTR",
        prices=[LabeledPrice(label=item.name, amount=item.price)],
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
            ok=False, error_message="Попробуй открыть /buy позже."
        )
        return
    await query.answer(
        ok=valid,
        error_message=None if valid else (
            "Счёт недействителен, усиление уже активно или оплата в процессе. "
            "Проверь /buy."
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
        await message.answer("Не удалось выдать усиление. Напиши /paysupport.")
        return
    await message.answer(
        f"✅ Усиление «{SHOP_ITEMS[key].name}» действует 24 часа.\n"
        "Проверить активные предметы можно в /buy."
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
        await message.reply("Открой /paysupport в личном чате с ботом.")
        return
    details = (command.args or "").strip()
    if not details or len(details) > 1800:
        await message.answer(
            "Опиши вопрос об оплате после /paysupport (до 1800 символов). "
            "Бот передаст текст обращения и данные твоего аккаунта владельцу."
        )
        return
    player = message.from_user
    if player is None or PAYMENT_SUPPORT_ID is None:
        await message.answer("Поддержка магазина пока недоступна.")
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
            "Не удалось отправить обращение. Попробуй позже."
        )
        return
    await message.answer("✅ Обращение отправлено владельцу бота.")
