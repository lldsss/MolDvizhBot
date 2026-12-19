import asyncio
import logging
from html import escape
from random import choice

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramMigrateToChat,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    InputRichMessage,
    Message,
    User,
)

from bot import keyboards as kb
from bot import object_editor, parades, promo_editor, shop, sponsors
from bot.activity import TrackActivity
from bot.config import (
    ACTIONS,
    ADMIN_IDS,
    BOT_VERSION,
    COLLECTIONS,
)
from bot.media import reply_with_catalog_photo
from database import activity, parades as parade_db
from database import requests as rq

router = Router()
tracker = TrackActivity()
router.message.middleware(tracker)
router.callback_query.middleware(tracker)
router.pre_checkout_query.middleware(tracker)
logger = logging.getLogger(__name__)
VERSION_MESSAGE = f"Версия бота: {BOT_VERSION}"

EVENT_PROMPTS = {
    "name": "Укажи название ивента",
    "description": "Укажи описание ивента",
    "cd": "На сколько секунд сократить перерыв между вылазками?",
    "prim": "На сколько процентных пунктов снизить риск неудачи?",
    "level": "Укажи повышение уровня",
}
EVENT_CALLBACKS = {
    f"event_{key}"
    for key in (*EVENT_PROMPTS, "parameters", "start", "stop", "reset")
}
RANKINGS = {
    "total": "🏆 Топ-10 по всем чатам",
    "roof": "🏙 Топ-3 по крышам",
    "ride": "🚆 Топ-3 по поездам",
    "stalk": "🏚 Топ-3 по заброшенным объектам",
    "dig": "🔦 Топ-3 по подземным объектам",
}
MAX_COLLECTION_PAGE = 10**8


class Form(StatesGroup):
    event_parameter = State()


class CollectionPage(CallbackData, prefix="collection"):
    category: str
    page: int


class TopPage(CallbackData, prefix="top"):
    ranking: str
    page: int = 1


def is_admin(message: Message) -> bool:
    return (
        message.sender_chat is None
        and message.from_user is not None
        and message.from_user.id in ADMIN_IDS
    )


async def check_player_access(
    message: Message, player: User, *, welcome: bool = False
) -> bool:
    group = message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP)
    if not group and not (
        message.chat.type == ChatType.PRIVATE and player.id in ADMIN_IDS
    ):
        await message.answer(
            "🚫 Я работаю только в группах\n"
            "Добавь меня в группу и подпишись на канал разработчиков",
            reply_markup=kb.add_group,
        )
        return False

    if welcome:
        return True

    missing, _ = await sponsors.check_subscriptions(message.bot, player.id)
    if missing:
        await message.reply(
            "📢 Подпишись на эти каналы, затем нажми «Проверить подписку»",
            reply_markup=sponsors.subscribe_buttons(missing, player.id),
        )
        return False
    return True


@router.callback_query(sponsors.RecheckSubscription.filter())
async def recheck_subscription(
    callback: CallbackQuery, callback_data: sponsors.RecheckSubscription,
) -> None:
    message = callback.message
    user_id = callback.from_user.id
    if not isinstance(message, Message) or (
        callback_data.user_id != user_id
    ):
        await callback.answer("Вызови игровую команду сам", show_alert=True)
        return

    missing, failed = await sponsors.check_subscriptions(
        message.bot, user_id, refresh=True,
    )
    if missing:
        await callback.answer("Остались каналы для подписки", show_alert=True)
        keyboard = sponsors.subscribe_buttons(missing, user_id)
        if message.reply_markup != keyboard:
            try:
                await message.edit_reply_markup(reply_markup=keyboard)
            except TelegramBadRequest as error:
                if "message is not modified" not in error.message:
                    raise
    elif failed:
        await callback.answer(
            "Telegram не подтвердил все подписки. Попробуй повторить команду",
            show_alert=True,
        )
    else:
        await callback.answer(
            "Подписка подтверждена. Повтори команду", show_alert=True,
        )


async def prepare_player(
    message: Message, *, welcome: bool = False
) -> User | None:
    player = message.from_user
    if player is None or player.is_bot or message.sender_chat is not None:
        return None
    if not await check_player_access(message, player, welcome=welcome):
        return None
    await rq.register_player(
        player.id, player.full_name, message.chat.id, message.chat.full_name, player.username
    )
    return player


async def send_message_to_all_chats(text: str, bot: Bot) -> None:
    for chat_id in await rq.all_chats_ids():
        if chat_id >= 0:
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
async def command_start(message: Message, command: CommandObject) -> None:
    if command.args == "shop":
        await shop.show_shop(message)
        return
    player = await prepare_player(message, welcome=True)
    if player is None:
        return
    await message.reply(
        f"<b>👋 Привет, {escape(player.full_name)}!</b>\n"
        "Выбери направление для первой вылазки\n"
        "Таймер для всех направлений общий\n\n"
        "🏙 /roof — крыши\n"
        "🚆 /ride — поезда\n"
        "🏚 /stalk — заброшенные объекты\n"
        "🔦 /dig — подземелья\n\n"
        "🎉 /parad — собрать парад от 2 до 15 игроков\n\n"
        "<b>🧭 Дневник игрока</b>\n"
        "👤 /me — профиль\n"
        "📖 /collection — объекты\n"
        "⭐ /level — до повышения\n"
        "🏆 /top — рейтинги\n"
        "🎟 /promo — ввести промокод\n"
        "🛍 /buy — магазин усилений\n\n"
        "📢 Для игры подпишись на обязательные каналы",
        parse_mode="HTML",
        reply_markup=sponsors.subscribe_buttons(
            await sponsors.required_channels(), player.id,
        ),
    )


@router.message(Command(*ACTIONS))
async def go(message: Message, command: CommandObject) -> None:
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        if message.chat.type == ChatType.PRIVATE:
            await message.answer(
                "Отправляйся на вылазку в групповом чате",
                reply_markup=kb.add_group,
            )
        return
    player = await prepare_player(message)
    if player is None:
        return
    action = command.command
    result = await rq.play_action(player.id, action, message.chat.id)
    if isinstance(result, int):
        minutes, seconds = divmod(result, 60)
        await message.reply(
            f"<b>⏳ Перерыв между вылазками</b>\n"
            f"Следующая вылазка через <b>{minutes} мин {seconds} с</b>",
            parse_mode="HTML",
        )
        return
    if result is None:
        await message.reply("Для твоего уровня сейчас нет доступных объектов")
        return

    name = escape(result["name"])
    points = format_xp_word(result["xp"])
    infinitive, past_tense, failures = ACTIONS[action]
    if result["prim"]:
        caption = (
            f"<b>⚠️ Неудачная вылазка</b>\nТы хотел {infinitive} {name}, "
            f"{choice(failures)}\n\n"
            f"<b>{points}</b>"
        )
    else:
        caption = f"<b>🎉 Удачная вылазка</b>\nТы {past_tense} {name}\n\n"
        caption += f"<b>+{points}</b>"
    if result["new"]:
        found, total = result["counts"]
        caption += f"\n✨ Новый объект в коллекции! {found}/{total}\n📖 /collection"
    if not await reply_with_catalog_photo(
        message, result["photo"], caption, category=action, name=result["name"],
    ):
        await message.reply(caption, parse_mode="HTML")


@router.message(Command("parad"))
async def command_parade(message: Message) -> None:
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await message.answer("Собрать парад можно в группе", reply_markup=kb.add_group)
        return
    player = await prepare_player(message)
    if player is None:
        return
    parade = await parade_db.create(message.chat.id, message.message_id, player.id)
    if isinstance(parade, str):
        await message.reply(parade)
        return
    if parade is None:
        await message.reply("Для твоего уровня сейчас нет доступных объектов")
        return
    await parades.publish(message, parade)


@router.callback_query(parades.ParadeButton.filter())
async def parade_button(
    callback: CallbackQuery, callback_data: parades.ParadeButton,
) -> None:
    message = callback.message
    if (not isinstance(message, Message) or message.forward_origin
            or message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP)
            or callback.from_user.is_bot):
        await callback.answer("Открой исходную карточку парада в группе")
        return
    if callback_data.action not in ("leave", "cancel") and not await check_player_access(
        message, callback.from_user
    ):
        await callback.answer("Для игры нужна подписка")
        return
    await parades.handle_button(callback, callback_data, message)


@router.message(Command("me"))
async def command_me(message: Message) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    stats, counts = await rq.profile(player.id)
    found = sum(pair[0] for pair in counts.values())
    total = sum(pair[1] for pair in counts.values())
    lines = [
        f"<b>👤 {escape(stats['name'])}</b>",
        f"⭐ Уровень <b>{stats['level']}</b>",
        f"🎯 Очки уровня <b>{stats['xp_total']}</b>",
        "",
        "<b>По направлениям</b>",
    ]
    for action, label in COLLECTIONS.items():
        lines.append(f"{label} — {stats[f'xp_{action}']}")
    lines.extend([
        "",
        f"📖 /collection — объекты <b>{found}/{total}</b>",
        "⬆️ /level — до следующего уровня",
    ])
    await message.reply("\n".join(lines), parse_mode="HTML")


async def collection_view(
    player_id: int, category: str = "", page: int = 1
) -> tuple[str, InlineKeyboardMarkup]:
    if not category:
        counts = await rq.collection_counts(player_id)
        buttons = []
        for key, label in COLLECTIONS.items():
            found, total = counts[key]
            data = CollectionPage(category=key, page=1).pack()
            buttons.append([(f"{label} ({found}/{total})", data)])
        return "<b>📖 Коллекция объектов</b>", kb.menu(*buttons)

    rows = await rq.collection_page(player_id, category, page)
    lines = [f"<b>{COLLECTIONS[category]}</b>", f"📄 страница {page}", ""]
    for row in rows[:15]:
        mark = "✅" if row["found"] else "❌"
        lines.append(f"{mark} {escape(row['name'][:120])}")
    if not rows:
        lines.append("На этой странице объектов нет")

    navigation = []
    if page > 1:
        previous = CollectionPage(category=category, page=page - 1).pack()
        navigation.append(("‹ Назад", previous))
    if len(rows) > 15 and page < MAX_COLLECTION_PAGE:
        following = CollectionPage(category=category, page=page + 1).pack()
        navigation.append(("Дальше ›", following))
    back = [("К коллекции", CollectionPage(category="", page=1).pack())]
    keyboard = kb.menu(navigation, back) if navigation else kb.menu(back)
    return "\n".join(lines), keyboard


@router.message(Command("collection"))
async def collection(message: Message, command: CommandObject) -> None:
    player = await prepare_player(message)
    if player is None:
        return
    args = (command.args or "").split()
    try:
        category = args[0] if args else ""
        page = int(args[1]) if len(args) == 2 else 1
        if args and (
            category not in COLLECTIONS
            or len(args) > 2
            or not 1 <= page <= MAX_COLLECTION_PAGE
        ):
            raise ValueError
    except ValueError:
        await message.reply("Пример: /collection roof 1\nКатегории: "
                            "roof, ride, stalk, dig")
        return
    text, keyboard = await collection_view(player.id, category, page)
    await message.reply(text, reply_markup=keyboard, parse_mode="HTML")


@router.callback_query(CollectionPage.filter())
async def browse_collection(
    callback: CallbackQuery, callback_data: CollectionPage
) -> None:
    message = callback.message
    player = callback.from_user
    if (
        not isinstance(message, Message)
        or message.reply_to_message is None
        or message.reply_to_message.from_user is None
        or message.reply_to_message.from_user.id != player.id
    ):
        await callback.answer("Открой свою /collection", show_alert=True)
        return
    category, page = callback_data.category, callback_data.page
    if category not in ("", *COLLECTIONS) or not (
        1 <= page <= MAX_COLLECTION_PAGE
    ):
        await callback.answer("Открой /collection ещё раз", show_alert=True)
        return
    await callback.answer()
    if not await check_player_access(message, player):
        return
    text, keyboard = await collection_view(player.id, category, page)
    try:
        await message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


ADMIN_GREETING = (
    "<b>⚙ Панель администратора</b>\nВыберите раздел\n"
    "В группе вводите значения ответом на сообщение бота"
)


@router.message(Command("admin"), is_admin)
async def command_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(ADMIN_GREETING, reply_markup=kb.admin_panel,
                         parse_mode="HTML")


@router.callback_query(F.data.in_({"admin_home", "admin_promos"}))
async def admin_menu(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    if not isinstance(callback.message, Message):
        await callback.answer("Откройте /admin ещё раз", show_alert=True)
        return
    await state.clear()
    await callback.answer()
    if callback.data == "admin_home":
        message = callback.message
        show_panel = message.answer if message.photo else message.edit_text
        await show_panel(ADMIN_GREETING, parse_mode="HTML",
                         reply_markup=kb.admin_panel)
    else:
        await callback.message.edit_text("<b>🎟 Промокоды</b>",
                                         parse_mode="HTML",
                                         reply_markup=kb.promo_panel)


@router.callback_query(F.data == "admin_summary")
async def admin_summary(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    if not isinstance(callback.message, Message):
        await callback.answer("Откройте /admin ещё раз", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    stats = await activity.summary()
    users, chats = stats["users"], stats["chats"]
    await callback.message.edit_text(
        "<b>📊 Сводка</b>\nАктивность и новые за последние 24 часа\n\n"
        "<b>👤 Пользователи</b>\n"
        f"Всего: {users['total']}\nАктивных: {users['active']}\n"
        f"Новых: {users['new']}\n\n"
        "<b>👥 Групповые чаты</b>\n"
        f"Всего: {chats['total']}\nАктивных: {chats['active']}\n"
        f"Новых: {chats['new']}",
        parse_mode="HTML", reply_markup=kb.menu([kb.HOME]),
    )


@router.callback_query(F.data.startswith("promo_"))
async def promo_button(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await promo_editor.handle_button(callback, state)


@router.callback_query(sponsors.SponsorPanel.filter())
async def sponsor_panel(
    callback: CallbackQuery, callback_data: sponsors.SponsorPanel,
    state: FSMContext,
) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    message = callback.message
    if not isinstance(message, Message):
        await callback.answer("Открой /admin ещё раз", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    if callback_data.action == "add":
        await sponsors.begin(message)
    elif callback_data.action in ("public", "id"):
        await sponsors.choose_method(message, state, callback_data.action)
    elif callback_data.action == "remove":
        await sponsors.remove(callback_data.value)
        await sponsors.show(message)
    elif callback_data.action == "list":
        await sponsors.show(message, callback_data.value)


@router.callback_query(F.data.startswith("sponsor_save_"))
async def save_sponsor(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await sponsors.confirm(callback, state)


@router.callback_query(F.data == "admin_version")
async def version_callback(callback: CallbackQuery) -> None:
    if callback.from_user.id in ADMIN_IDS:
        await callback.answer(VERSION_MESSAGE, show_alert=True)
    else:
        await callback.answer("Только для администратора", show_alert=True)


@router.callback_query(shop.ShopDiscount.filter())
async def shop_discount(
    callback: CallbackQuery, callback_data: shop.ShopDiscount, state: FSMContext,
) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await shop.discount_button(callback, callback_data, state)


@router.callback_query(F.data.in_(EVENT_CALLBACKS))
async def event_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    message = callback.message
    if not isinstance(message, Message):
        await callback.answer(
            "Открой /admin и выбери «События»", show_alert=True
        )
        return

    await callback.answer()
    await state.clear()
    parameter = callback.data.removeprefix("event_")
    if parameter == "parameters":
        event = await rq.get_event_data_for_admin()
        await message.reply(
            f"<b>{escape(event['name'])}</b>\n"
            f"{escape(event['description'])}\n\n"
            f"Сокращение перерыва: {event['cd']} с\n"
            f"Снижение риска: {event['prim']}%\n"
            f"Повышение уровня: {event['level']}\n"
            f"Статус: {'запущен' if event['activated'] else 'остановлен'}",
            reply_markup=kb.event_parameters, parse_mode="HTML",
        )
    elif parameter == "reset":
        await rq.event_reset()
        await message.reply("Настройки ивента сброшены",
                            reply_markup=kb.event_parameters)
    elif parameter in ("start", "stop"):
        active = parameter == "start"
        event = await rq.set_event_active(active)
        status = "запущен" if active else "остановлен"
        if event is None:
            await message.reply(f"Ивент уже {status}",
                                reply_markup=kb.event_parameters)
            return
        await message.reply(f"Ивент {event['name']} {status}",
                            reply_markup=kb.event_parameters, parse_mode=None)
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
        await message.reply(EVENT_PROMPTS[parameter],
                            reply_markup=kb.admin_cancel)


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
            f"<b>{heading}</b>\n✅ Всё готово к повышению\n\n"
            "<i>При повышении уровня обнуляются очки и цель уровня\n"
            "Коллекция сохранится\n"
            "Перерыв между вылазками станет короче, риск неудачи снизится</i>",
            reply_markup=kb.level_up,
            parse_mode="HTML",
        )
        return
    lines = [f"<b>{heading} → {progress['level'] + 1}</b>", ""]
    for action in COLLECTIONS:
        mark = "✅" if status[f"xp_{action}"] else "▫️"
        points = progress["scores"][action]
        target = requirements["xp"]
        left = max(0, target - points)
        detail = f"осталось {left}" if left else "готово"
        lines.append(f"{mark} {COLLECTIONS[action]}: {points}/{target} — "
                     f"{detail}")
    mark = "✅" if status["object"] else "▫️"
    target_name = escape(requirements["object"])
    hint = " ".join("/" + c for c in progress["commands"])
    lines.append(f"{mark} Цель уровня: «{target_name}» {hint}")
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
        await message.reply("Сейчас повышение недоступно. Проверь /level")
        return
    await message.edit_text(
        f"<b>✅ Твой уровень повышен!</b>\nНовый уровень: {level}",
        parse_mode="HTML",
    )


def ranking_table(title: str, entries: list[dict]) -> InputRichMessage:
    parts = [f"<h2>{escape(title)}</h2>"]
    if entries:
        parts.append("<table bordered striped><tr><th>№</th><th>Имя</th>"
                     "<th>Очки</th><th>Уровень</th></tr>")
        for place, entry in enumerate(entries, 1):
            name = escape(entry["name"])
            parts.append(
                f'<tr><td align="center">{place}</td><td>{name}</td>'
                f'<td align="center"><b>{entry["xp"]}</b></td>'
                f'<td align="center">{entry["level"]}</td></tr>'
            )
        parts.append("</table>")
    else:
        parts.append("<p>Пока нет результатов. Отправляйся на первую вылазку!</p>")
    return InputRichMessage(html="".join(parts), skip_entity_detection=True)


async def top_view(
    message: Message, selection: TopPage
) -> tuple[InputRichMessage, InlineKeyboardMarkup | None]:
    if selection.ranking == "chat":
        entries = await rq.get_chat_top(message.chat.id)
        return ranking_table("🏆 Топ-10 этого чата", entries), kb.menu(
            [("‹ Общий топ", TopPage(ranking="global").pack())]
        )

    categories = list(RANKINGS)
    page = min(selection.page, len(categories))
    category = categories[page - 1]
    rankings = await rq.get_global_top(category)
    rows = []
    if message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        rows.append([("Топ чата", TopPage(ranking="chat").pack())])
    navigation = []
    if page > 1:
        previous = TopPage(ranking="global", page=page - 1).pack()
        navigation.append(("‹ Назад", previous))
    if page < len(categories):
        following = TopPage(ranking="global", page=page + 1).pack()
        navigation.append(("Дальше ›", following))
    if navigation:
        rows.append(navigation)
    return ranking_table(RANKINGS[category], rankings[category]), kb.menu(*rows) if rows else None


@router.message(Command("top"))
async def command_top(message: Message, command: CommandObject) -> None:
    if await prepare_player(message) is None:
        return
    ranking = "global"
    if (command.args or "").strip().lower() == "chat":
        if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
            await message.reply("Открой /top в группе и нажми «Топ чата»")
            return
        ranking = "chat"
    table, keyboard = await top_view(message, TopPage(ranking=ranking))
    await message.reply_rich(table, reply_markup=keyboard)


@router.callback_query(TopPage.filter())
async def browse_top(callback: CallbackQuery, callback_data: TopPage) -> None:
    message = callback.message
    if (
        not isinstance(message, Message)
        or callback_data.ranking not in ("global", "chat")
        or callback_data.page < 1
        or (callback_data.ranking == "chat" and message.chat.type not in (
            ChatType.GROUP, ChatType.SUPERGROUP
        ))
    ):
        await callback.answer("Открой /top ещё раз", show_alert=True)
        return
    await callback.answer()
    if not await check_player_access(message, callback.from_user):
        return
    table, keyboard = await top_view(message, callback_data)
    try:
        await message.edit_text(rich_message=table, reply_markup=keyboard)
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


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
    result = await rq.use_promo(code, player.id, message.chat.id)
    await message.reply(result, parse_mode="HTML")


@router.callback_query(F.data == "admin_objects")
async def open_objects(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await callback.answer()
    if isinstance(callback.message, Message):
        await object_editor.show_categories(callback.message, state)


@router.callback_query(object_editor.ObjectPanel.filter())
async def object_panel(
    callback: CallbackQuery, callback_data: object_editor.ObjectPanel,
    state: FSMContext,
) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await object_editor.handle_button(callback, callback_data, state)


@router.callback_query(F.data.startswith("save_object_"))
async def save_object(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Только для администратора", show_alert=True)
        return
    await object_editor.confirm(callback, state)


router.message.register(shop.show_shop, Command("buy"))
router.message.register(shop.payment_support, Command("paysupport"))
router.message.register(shop.payment_terms, Command("terms"))
router.message.register(shop.successful_payment, F.successful_payment)
router.message.register(shop.refunded_payment, F.refunded_payment)
router.message.register(shop.enter_discount, shop.DiscountEdit.percent, is_admin)
router.callback_query.register(shop.shop_button, shop.ShopAction.filter())
router.pre_checkout_query.register(shop.pre_checkout)
router.message.register(sponsors.enter_public, sponsors.SponsorEdit.public, is_admin)
router.message.register(sponsors.enter_id, sponsors.SponsorEdit.channel_id, is_admin)
router.message.register(sponsors.enter_link, sponsors.SponsorEdit.link, is_admin)
router.message.register(sponsors.enter_title, sponsors.SponsorEdit.title, is_admin)
router.message.register(promo_editor.enter_code, promo_editor.Promo.code,
                        is_admin)
router.message.register(promo_editor.enter_number,
                        promo_editor.Promo.activations, is_admin)
router.message.register(promo_editor.enter_number, promo_editor.Promo.xp,
                        is_admin)
router.message.register(object_editor.enter_search, object_editor.Editor.search, is_admin)
router.message.register(object_editor.enter_name, object_editor.Editor.name, is_admin)
router.message.register(object_editor.enter_name, object_editor.Editor.rename, is_admin)
router.message.register(object_editor.enter_field, object_editor.Editor.field, is_admin)
router.message.register(object_editor.enter_parameters,
                        object_editor.Editor.parameters, is_admin)
router.message.register(object_editor.enter_photo, object_editor.Editor.photo, is_admin)


@router.message(Form.event_parameter)
async def set_event_parameter(message: Message, state: FSMContext) -> None:
    if not is_admin(message):
        return
    parameter = (await state.get_data()).get("parameter")
    if parameter not in EVENT_PROMPTS:
        await state.clear()
        await message.reply("Открой /admin и выбери «События»")
        return
    if not message.text:
        await message.reply(EVENT_PROMPTS[parameter],
                            reply_markup=kb.admin_cancel)
        return
    value = message.text.strip()
    if parameter in ("cd", "prim", "level"):
        try:
            value = int(value)
        except ValueError:
            await message.reply("Введите целое число",
                                reply_markup=kb.admin_cancel)
            return
    try:
        await rq.set_event_parameters(parameter, value)
    except ValueError as error:
        await message.reply(str(error), reply_markup=kb.admin_cancel)
        return
    await state.clear()
    await message.reply("✓ Настройки события сохранены",
                        reply_markup=kb.event_parameters)
