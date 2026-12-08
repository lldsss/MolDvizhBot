import asyncio
import logging
from html import escape, unescape
from random import choice

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramMigrateToChat,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ChatMemberRestricted, Message, User

from bot import keyboards as kb
from bot.config import ACTIONS, ADMIN_ID, CHANNEL_ID, WHITELIST
from database import requests as rq

router = Router()
logger = logging.getLogger(__name__)

EVENT_PROMPTS = {
    "name": "Укажи название ивента",
    "description": "Укажи описание ивента",
    "cd": "Укажи понижение КД (в секундах)",
    "prim": "Укажи понижение прима (в процентах)",
    "level": "Укажи повышение уровня",
}
EVENT_CALLBACKS = {
    f"event_{key}"
    for key in (*EVENT_PROMPTS, "parameters", "start", "stop", "reset")
}
RANKINGS = {
    "total": "🏆 Топ-10 по всем чатам",
    "roof": "Топ-3 руфера",
    "ride": "Топ-3 зацепера",
    "stalk": "Топ-3 сталкера",
    "dig": "Топ-3 диггера",
}
DISCIPLINES = {
    "roof": "руфинг",
    "ride": "зцпч",
    "stalk": "сталкерство",
    "dig": "диггерство",
}


class Form(StatesGroup):
    event_parameter = State()


def is_admin(message: Message) -> bool:
    return (
        message.sender_chat is None
        and message.from_user is not None
        and message.from_user.id == ADMIN_ID
    )


async def check_player_access(
    message: Message, player: User, *, welcome: bool = False
) -> bool:
    group = message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)
    if not group and not (
        message.chat.type == ChatType.PRIVATE and player.id == ADMIN_ID
    ):
        await message.answer(
            "🚫 Я работаю только в группах. Добавь меня в группу "
            "и подпишись на канал разработчика.",
            reply_markup=kb.add_group,
        )
        return False

    if message.chat.id not in WHITELIST:
        await message.reply(
            "Бот находится в разработке и тут работать не будет"
        )
        return False

    if welcome or player.id == ADMIN_ID:
        return True

    try:
        member = await message.bot.get_chat_member(CHANNEL_ID, player.id)
    except TelegramAPIError as error:
        logger.warning("Ошибка проверки подписки (%s)", type(error).__name__)
        await message.reply("Не удалось проверить подписку. Попробуй позже.")
        return False

    if member.status in (
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.CREATOR,
    ) or (isinstance(member, ChatMemberRestricted) and member.is_member):
        return True

    await message.reply(
        "🚫 Для работы <b>подпишись на каналы разработчика и спонсоров</b>",
        reply_markup=kb.channels,
        parse_mode="HTML",
    )
    return False


async def prepare_player(
    message: Message, *, welcome: bool = False
) -> User | None:
    player = message.from_user
    if player is None or player.is_bot or message.sender_chat is not None:
        return None
    if not await check_player_access(message, player, welcome=welcome):
        return None
    await rq.register_player(
        player.id, player.full_name, message.chat.id, message.chat.full_name
    )
    return player


async def send_message_to_all_chats(text: str, bot: Bot) -> None:
    for chat_id in await rq.all_chats_ids():
        if chat_id not in WHITELIST:
            continue
        for attempt in range(2):
            try:
                await bot.send_message(chat_id, text, parse_mode="HTML")
            except TelegramRetryAfter as error:
                if attempt == 0:
                    await asyncio.sleep(error.retry_after)
                    continue
                logger.warning("Telegram отложил рассылку повторно")
            except (
                TelegramForbiddenError,
                TelegramMigrateToChat,
                TelegramNotFound,
            ):
                await rq.delete_chat(chat_id)
            except TelegramAPIError as error:
                logger.warning("Ошибка рассылки (%s)", type(error).__name__)
            break


def format_xp_word(value: int) -> str:
    end = abs(value) % 100
    word = "очков"
    if not 11 <= end <= 14:
        if end % 10 == 1:
            word = "очко"
        elif 2 <= end % 10 <= 4:
            word = "очка"
    return f"{value} {word}"


@router.message(CommandStart())
async def command_start(message: Message) -> None:
    player = await prepare_player(message, welcome=True)
    if player is None:
        return
    await message.reply(
        f"<b>👋 Привет, {escape(player.full_name)}!</b>\n"
        "Добро пожаловать в МДБота, чтобы всё работало, добавь бота в группу "
        "и подпишись на каналы",
        parse_mode="HTML",
    )


@router.message(Command(*ACTIONS))
async def go(message: Message, command: CommandObject) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    action = command.command
    result = await rq.play_action(player.id, action)
    if isinstance(result, int):
        minutes, seconds = divmod(result, 60)
        await message.reply(
            f"<b>⏳ Подожди {minutes} мин {seconds} с, "
            "чтобы лазать дальше</b>",
            parse_mode="HTML",
        )
        return
    if result is None:
        await message.reply("Для твоего уровня сейчас нет доступных объектов.")
        return

    name = escape(result["name"])
    points = format_xp_word(result["xp"])
    infinitive, past_tense, failures = ACTIONS[action]
    if result["prim"]:
        caption = (
            f"❌ Ты хотел {infinitive} {name}, {choice(failures)}\n"
            f"<b>{points}</b>"
        )
    else:
        caption = f"🎉 Ты успешно {past_tense} {name}!\n<b>+{points}</b>"
    if result["photo"]:
        try:
            await message.reply_photo(
                result["photo"], caption=caption, parse_mode="HTML"
            )
            return
        except TelegramBadRequest:
            logger.warning("Telegram отклонил фотографию объекта")
    await message.reply(caption, parse_mode="HTML")


@router.message(Command("me"))
async def command_me(message: Message) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    stats = await rq.get_user_data(player.id)
    lines = [
        f"👤 <b>Статистика {escape(stats['name'])}</b>",
        f"⭐️ Уровень: {stats['level']}",
        f"🏆 Всего очков: {stats['xp_total']}",
        "",
    ]
    for action, label in DISCIPLINES.items():
        points = stats[f"xp_{action}"]
        lines.append(f"Очков за {label}: {points}")
    await message.reply("\n".join(lines), parse_mode="HTML")


@router.message(Command("event"))
async def configure_event(message: Message, state: FSMContext) -> None:
    if is_admin(message):
        await state.clear()
        await message.reply(
            "Укажи параметры ивента", reply_markup=kb.event_parameters
        )


@router.callback_query(F.data.in_(EVENT_CALLBACKS))
async def event_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Только для администратора", show_alert=True)
        return
    message = callback.message
    if not isinstance(message, Message):
        await callback.answer("Открой /event ещё раз", show_alert=True)
        return

    await callback.answer()
    await state.clear()
    parameter = callback.data.removeprefix("event_")
    if parameter == "parameters":
        event = await rq.get_event_data_for_admin()
        await message.reply(
            f"{event['name']}\n{event['description']}\n"
            f"Понижение КД: {event['cd']} с\n"
            f"Понижение прима: {event['prim']}%\n"
            f"Повышение уровня: {event['level']}\n"
            f"Статус: {'запущен' if event['activated'] else 'остановлен'}",
            parse_mode=None,
        )
    elif parameter == "reset":
        await rq.event_reset()
        await message.reply("Настройки ивента сброшены")
    elif parameter in ("start", "stop"):
        active = parameter == "start"
        event = await rq.set_event_active(active)
        status = "запущен" if active else "остановлен"
        if event is None:
            await message.reply(f"Ивент уже {status}")
            return
        await message.reply(f"Ивент {event['name']} {status}", parse_mode=None)
        name = escape(event["name"])
        if active:
            text = f"<b>🎊 Ивент «{name}»!</b>\n{escape(event['description'])}"
        else:
            text = (
                f"<b>Ивент «{name}» закончился</b>\n"
                "До встречи в следующих ивентах!"
            )
        await send_message_to_all_chats(text, callback.bot)
    else:
        await state.update_data(parameter=parameter)
        await state.set_state(Form.event_parameter)
        await message.reply(EVENT_PROMPTS[parameter])


@router.message(Command("level"))
async def command_level(message: Message) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    progress = await rq.get_level_progress(player.id)
    heading = f"⭐️ Твой уровень: {progress['level']}"
    requirements = progress["requirements"]
    status = progress["status"]
    if requirements is None:
        await message.reply(
            f"<b>{heading}</b>\n\n"
            "<i>Это максимальный уровень, повысить его нельзя</i>",
            parse_mode="HTML",
        )
        return
    if all(status.values()):
        await message.reply(
            f"<b>{heading}\n‼️ Ты можешь его повысить!</b>\n\n"
            "<i>При повышении уровня обнуляются очки и прогресс "
            "по объектам, но КД и шанс приняться станут меньше "
            "и объекты станут лучше</i>",
            reply_markup=kb.level_up,
            parse_mode="HTML",
        )
        return
    lines = [f"<b>{heading}\n🚫 Пока ты не можешь его повысить</b>", ""]
    for action, label in DISCIPLINES.items():
        mark = "✅" if status[f"xp_{action}"] else "❌"
        lines.append(f"{mark} Есть {requirements['xp']} очков за {label}")
    mark = "✅" if status["object"] else "❌"
    lines.append(f"{mark} Выпал объект «{escape(requirements['object'])}»")
    await message.reply("\n".join(lines), parse_mode="HTML")


@router.callback_query(F.data == "level_up")
async def level_up(callback: CallbackQuery) -> None:
    player = callback.from_user
    message = callback.message
    if (
        not isinstance(message, Message)
        or message.reply_to_message is None
        or message.reply_to_message.from_user is None
        or message.reply_to_message.from_user.id != player.id
    ):
        await callback.answer("Отправь свою команду /level", show_alert=True)
        return
    await callback.answer()
    if not await check_player_access(message, player):
        return
    level = await rq.level_up(player.id)
    if level is None:
        await message.reply("Сейчас повышение недоступно. Проверь /level.")
        return
    await message.edit_text(
        f"<b>✅ Твой уровень повышен!</b>\nНовый уровень: {level}",
        parse_mode="HTML",
    )


@router.message(Command("top"))
async def command_top(message: Message) -> None:
    if await prepare_player(message) is None:
        return
    rankings = await rq.get_global_top()
    medals = ("🥇", "🥈", "🥉")
    sections = []
    for category, title in RANKINGS.items():
        lines = [f"<b>{title}</b>"]
        for place, entry in enumerate(rankings[category], start=1):
            medal = medals[place - 1] if place <= len(medals) else f"{place}."
            name = escape(entry["name"][:129])
            line = f"{medal} {name} — {entry['xp']} очков"
            if category == "total":
                line += f" | {entry['level']} уровень"
            lines.append(line)
        sections.append("\n".join(lines))
    # Each section fits Telegram's limit on its own, even with long names.
    page = ""
    for section in sections:
        candidate = f"{page}\n\n{section}" if page else section
        if len(unescape(candidate).encode("utf-16-le")) > 2 * 4096:
            await message.reply(page, parse_mode="HTML")
            page = section
        else:
            page = candidate
    await message.reply(page, parse_mode="HTML")


@router.message(Command("add_promo"))
async def command_add_promo(message: Message, command: CommandObject) -> None:
    if not is_admin(message):
        return
    try:
        code, activations, xp = (command.args or "").split()
        result = await rq.add_promo(code.upper(), int(xp), int(activations))
    except ValueError:
        await message.reply(
            "Неверный формат!\n/add_promo [code] [activations] [xp]"
        )
        return
    await message.reply(result, parse_mode="HTML")


@router.message(Command("promo"))
async def command_promo(message: Message, command: CommandObject) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    codes = (command.args or "").split(maxsplit=1)
    if not codes:
        await message.reply(
            "<b>❌ Промокод не может быть пустым</b>\n"
            "Для использования введи /promo [CODE]",
            parse_mode="HTML",
        )
        return
    code = codes[0].upper()
    result = await rq.use_promo(code, player.id)
    await message.reply(result, parse_mode="HTML")


@router.message(Command("delete_all_promo"))
async def command_delete_all_promo(message: Message) -> None:
    if is_admin(message):
        await message.reply(await rq.delete_all_promo())


@router.message(Form.event_parameter)
async def set_event_parameter(message: Message, state: FSMContext) -> None:
    if not is_admin(message):
        return
    parameter = (await state.get_data()).get("parameter")
    if parameter not in EVENT_PROMPTS:
        await state.clear()
        await message.reply("Открой /event ещё раз")
        return
    if not message.text:
        await message.reply(EVENT_PROMPTS[parameter])
        return
    value = message.text.strip()
    try:
        if parameter in ("cd", "prim", "level"):
            value = int(value)
        await rq.set_event_parameters(parameter, value)
    except ValueError:
        await message.reply(
            f"Недопустимое значение. {EVENT_PROMPTS[parameter]}"
        )
        return
    await state.clear()
    await message.reply(f"Установлено {parameter}: {value}", parse_mode=None)
