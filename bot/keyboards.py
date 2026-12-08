from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

channels = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="Канал разработчика",
                url="https://t.me/rooferskiybotchannel",
            ),
        ]
    ]
)

add_group = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="Добавить бота в группу",
                url="https://t.me/moldvizh_bot?startgroup=addgroup",
            ),
        ]
    ]
)


def menu(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=text, callback_data=data)
         for text, data in row]
        for row in rows
    ])


HOME = ("‹ В админ-панель", "admin_home")
PROMOS = ("‹ К промокодам", "admin_promos")
admin_panel = menu(
    [("🎟 Промокоды", "admin_promos"), ("🎉 События", "event_parameters")],
    [("Редактор объектов", "admin_objects"), ("Версия", "admin_version")],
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
        [InlineKeyboardButton(text="Редактор объектов",
                              callback_data="admin_objects")],
        [InlineKeyboardButton(text="Сбросить", callback_data="event_reset")],
        [
            InlineKeyboardButton(
                text="Настройки", callback_data="event_parameters"
            ),
            InlineKeyboardButton(
                text="Версия бота", callback_data="admin_version"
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
