"""Меню команд Telegram для групп, лички и администратора."""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeChat,
    BotCommandScopeDefault,
)

from bot.config import ADMIN_ID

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
        (BotCommandScopeAllPrivateChats(), PRIVATE_COMMANDS),
    ]
    if ADMIN_ID is not None:
        admin_command = BotCommand(
            command="admin", description="⚙ Админ-панель"
        )
        menus.append((BotCommandScopeChat(chat_id=ADMIN_ID),
                      [admin_command, *PRIVATE_COMMANDS]))
    for scope, commands in menus:
        try:
            await bot.set_my_commands(commands, scope=scope)
        except TelegramAPIError as error:
            logger.warning("Не удалось установить команды %s (%s)",
                           scope.type, type(error).__name__)
