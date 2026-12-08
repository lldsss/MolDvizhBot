"""Настройки доступа и исходные данные для новой игры."""

ADMIN_ID = 1307205193
COOLDOWN = 3600
LEVEL_CD = 180
LEVEL_PRIM = 5
CHANNEL_ID = -1003041436132
WHITELIST = (-4957299085, -4900804206, ADMIN_ID, -1003636019065)


ROOFS = [
    {
        "name": "ЖК Дом на Беговой",
        "prim": 10,
        "xp": 10,
        "min_level": 0,
        "last_level": 1000,
        "photo": (
            "https://www.realty.ru/images/objects/original/novostroyka/jk_dom"
            "_na_begovoy_korp_3_horoshevskoe_sh_12_16_vl_2-20-385/1_Qsaa%20(4"
            ").jpg"
        ),
    },
    {
        "name": "ЖК Алые Паруса",
        "prim": 20,
        "xp": 15,
        "min_level": 0,
        "last_level": 0,
        "photo": "",
    },
]

TRAINS = [
    {
        "name": "ЭП2Д",
        "prim": 20,
        "xp": 25,
        "min_level": 0,
        "last_level": 1000,
        "photo": (
            "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2b/%D0%AD"
            "%D0%9F2%D0%94-0012%2C_Russia%2C_Moscow%2C_Moskva-Rizhskaya_-_Pod"
            "moskovnaya_stretch_%28Trainpix_208508%29.jpg/1200px-%D0%AD%D0%9F"
            "2%D0%94-0012%2C_Russia%2C_Moscow%2C_Moskva-Rizhskaya_-_Podmoskov"
            "naya_stretch_%28Trainpix_208508%29.jpg"
        ),
    },
]

ABANDONMENTS = [
    {
        "name": "Синий Зуб",
        "prim": 40,
        "xp": 60,
        "min_level": 0,
        "last_level": 1000,
        "photo": (
            "https://yandex-images.clstorage.net/55rlKK100/8f78b4ZO/Qb5nFqxHa"
            "m1loQhuKTT4piW8BMY54gyBVigaIgBL0AcqhScZ3jXcOhY5D8wpZT29mL4f82EpM"
            "df3fFtNFY92b-SKMkKJI3-JFaFZKpmQOQbkvVAH7dNYoMZob7LAOGagGLJhfmgiW"
            "92U7drtWCFb2xnszSdEa2fQd31va3Y946rS30f0zjUqaffTivn5NskEhG_CRVlge"
            "_LjiNlE9lkHIqnjUdw5M6qvJEzb60viaLuevV8GtvlEQXQNDnpWHfKq8c_EdXzn6"
            "xtmUXv5ycYK5JUtIIWb07ly88ub9tSIlzA6EVPs-6HKjKacO_lZE1r4Da7-5kX4N"
            "EIWTG4ax_zRqpMfF5bMZrh4phF7uZqGOjSmb7BVW0OK8MGpqvUEGzbwSENR3hoBy"
            "76HfQnZeeEo6P7enSTEuWYT5by9GoVdI_mQ3VUXfMRYOJeReyuphCjHNq_xNmizG"
            "pEhebtFBxvUUxshwx_p4mvupB0YqClQ-xnMjRwEldmkkdYeD5lH7_CIwNyX915GC"
            "anl08tpaiQZ1UXM43ZI0QowUQvrd_SaFXNqsoO922BKPUUcyLipUFuo3t4N5xXLB"
            "ZNl3jxIdUzCqNF_J8eMlijLtQPJiJgE20YVLwCFeTE6ssELGydGS3WQO5EAHElA6"
            "883buiIizDLWt68TrU2WZWwp-0uKqbvApgwj9X2_1d6CedSC6uZ9st2dZ_g56qBi"
            "MBi6Qvk9lgVgCmC4k_549itROyISzqQ2gtvHr8XZdr38oX-7rq0bMCZ0391la4HO"
            "MlEAiorqoTaBoUe8afJg2txYkn4R6dKxaD4kDHP6KGYv9SPC6mrculpTY0tdkQ6R"
            "AOnDzwaF32DmdA-hRUuJFt41QA4yVqXSNZH3aKn-JFYEmC56tVnKTeDSoBRrRlza"
            "y0lHpnLi7EpKE0sXSV3KVXw9A49KFa-EFnxnFamf2Y7mRUQKih4VpoEx_-yFHshq"
            "JFjmErE98t0w"
        ),
    },
]

SHELTERS = [
    {
        "name": "Рандом поддомник",
        "prim": 10,
        "xp": 15,
        "min_level": 0,
        "last_level": 1000,
        "photo": (
            "https://i.ytimg.com/vi/6d9vflDNph8/maxresdefault.jpg"
        ),
    },
]


ACTIONS = {
    "roof": (
        "руфануть",
        "руфанул",
        (
            "но ты свалился",
            "но тебя приняли",
            "но не смог сломать замок",
        ),
    ),
    "ride": (
        "катнуть",
        "катнул",
        (
            "но ты слетел",
            "но тебя приняли ТБ",
            "но тебя убило пантачом",
        ),
    ),
    "stalk": (
        "залезть на",
        "залез на",
        (
            "но тебя приняли",
            "но на тебя упал потолок",
        ),
    ),
    "dig": (
        "залезть в",
        "залез в",
        (
            "но ты застрял в вентшахте",
            "но тебя приняли",
            "но тебя спалила бабка",
        ),
    ),
}

LEVELS = [
    {"level": 1, "xp": 100, "object": "ЖК Дом на Беговой"},
    {"level": 2, "xp": 200, "object": "ЭП2Д"},
    {"level": 3, "xp": 300, "object": "ЖК Дом на Беговой"},
    {"level": 4, "xp": 400, "object": "ЖК Дом на Беговой"},
    {"level": 5, "xp": 500, "object": "ЖК Дом на Беговой"},
    {"level": 6, "xp": 600, "object": "ЖК Дом на Беговой"},
    {"level": 7, "xp": 700, "object": "ЖК Дом на Беговой"},
    {"level": 8, "xp": 800, "object": "ЖК Дом на Беговой"},
    {"level": 9, "xp": 900, "object": "ЖК Дом на Беговой"},
    {"level": 10, "xp": 1000, "object": "ЖК Дом на Беговой"},
]

STANDARD_ITEMS = [
    {"name": "болторез", "price": 20, "cd": 20, "prim": 0, "level": 0},
    {"name": "болгарка", "price": 40, "cd": 40, "prim": 0, "level": 0},
    {"name": "балаклава", "price": 20, "cd": 0, "prim": 20, "level": 0},
    {"name": "листик с залазами", "price": 15, "cd": 0, "prim": 0, "level": 2},
]
