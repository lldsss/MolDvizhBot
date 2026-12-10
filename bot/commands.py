"""Меню команд Telegram для групп, лички и администратора."""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllChatAdministrators,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeChat,
    BotCommandScopeDefault,
)

from bot.config import ADMIN_IDS

logger = logging.getLogger(__name__)
SHOP_COMMANDS = [
    BotCommand(command="buy", description="🛍 Магазин игровых усилений"),
    BotCommand(command="paysupport", description="💬 Вопрос об оплате"),
    BotCommand(command="terms", description="📋 Условия покупки"),
]
GROUP_COMMANDS = [
    BotCommand(command="start", description="👋 Начать игру"),
    BotCommand(command="roof", description="🏙 Исследовать крышу"),
    BotCommand(command="stalk", description="🏚 Исследовать заброшку"),
    BotCommand(command="dig", description="🔦 Исследовать подземелье"),
    BotCommand(command="ride", description="🚆 Проехать на поезде"),
    BotCommand(command="parad", description="🎉 Собрать парад"),
    BotCommand(command="me", description="👤 Посмотреть профиль"),
    BotCommand(command="collection", description="📖 Открыть коллекцию"),
    BotCommand(command="level", description="⭐ Посмотреть условия повышения"),
    BotCommand(command="top", description="🏆 Посмотреть рейтинги"),
    BotCommand(command="promo", description="🎟 Активировать промокод"),
    *SHOP_COMMANDS,
]
PRIVATE_COMMANDS = [GROUP_COMMANDS[0], *SHOP_COMMANDS]


async def register_commands(bot: Bot) -> None:
    menus = [
        (BotCommandScopeDefault(), GROUP_COMMANDS),
        (BotCommandScopeAllGroupChats(), GROUP_COMMANDS),
        (BotCommandScopeAllChatAdministrators(), GROUP_COMMANDS),
        (BotCommandScopeAllPrivateChats(), PRIVATE_COMMANDS),
    ]
    admin_menu = [
        BotCommand(command="admin", description="⚙ Админ-панель"),
        *PRIVATE_COMMANDS,
    ]
    for admin_id in ADMIN_IDS:
        menus.append((BotCommandScopeChat(chat_id=admin_id), admin_menu))
    updated = 0
    for scope, commands in menus:
        # A Russian-language list takes precedence over a language-neutral
        # list in the same scope, even if it was set by an earlier release.
        for language in ("", "ru"):
            try:
                await bot.set_my_commands(
                    commands, scope=scope, language_code=language
                )
            except TelegramAPIError as error:
                logger.warning(
                    "Не удалось обновить команды в меню %s (%s, %s)",
                    scope.type, language or "по умолчанию",
                    type(error).__name__,
                )
            else:
                updated += 1
    logger.info("Обновлено списков команд Telegram: %s из %s",
                updated, 2 * len(menus))
