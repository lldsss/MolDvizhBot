from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.config import CHANNEL_NAME, CHANNEL_URL


def add_group_keyboard(username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="👥 Добавить бота в группу",
            url=f"https://t.me/{username}?startgroup=addgroup",
        )],
        [InlineKeyboardButton(text=CHANNEL_NAME, url=CHANNEL_URL)],
    ])


PRODUCTION_USERNAME = "moldvizh_bot"
add_group = add_group_keyboard(PRODUCTION_USERNAME)


def menu(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=data)
         for text, data in row]
        for row in rows
    ])


HOME = ("‹ В админ-панель", "admin_home")
CANCEL = ("Отмена", "admin_home")
admin_cancel = menu([CANCEL])
PROMOS = ("‹ К промокодам", "admin_promos")
admin_panel = menu(
    [("🎟 Промокоды", "admin_promos"), ("🎉 События", "event_parameters")],
    [("🛠 Редактор объектов", "admin_objects"), ("ℹ️ Версия", "admin_version")],
    [("📣 Каналы спонсоров", "sponsors:list:0"), ("📊 Сводка", "admin_summary")],
    [("🏷 Скидки в магазине", "shop_discount:"), ("📢 Объявление", "admin_announcement")],
)
promo_panel = menu(
    [("Создать промокод", "promo_new")],
    [("Удалить все промокоды", "promo_delete")],
    [HOME],
)
promo_back = menu([PROMOS])


event_parameters = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="Название", callback_data="event_name"),
            InlineKeyboardButton(
                text="Описание", callback_data="event_description"
            ),
        ],
        [
            InlineKeyboardButton(text="Таймер", callback_data="event_cd"),
            InlineKeyboardButton(text="Риск", callback_data="event_prim"),
            InlineKeyboardButton(text="Уровень", callback_data="event_level"),
        ],
        [
            InlineKeyboardButton(
                text="Запустить", callback_data="event_start"
            ),
            InlineKeyboardButton(
                text="Остановить", callback_data="event_stop"
            ),
        ],
        [InlineKeyboardButton(text="Сбросить", callback_data="event_reset")],
        [
            InlineKeyboardButton(
                text="Настройки", callback_data="event_parameters"
            ),
        ],
        [InlineKeyboardButton(text=HOME[0], callback_data=HOME[1])],
    ]
)

level_up = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="Повысить уровень!", callback_data="level_up"
            ),
        ]
    ]
)
