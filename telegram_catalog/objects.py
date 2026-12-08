"""Игровые объекты. Границы уровней включительные, prim задан в процентах."""

from telegram_catalog.rooferskiy import ROOFERSKIY_ROOFS

BEGOVOY_PHOTO = "photos/dom_na_begovoy.jpg"
BELART_PHOTO = (
    "https://cdn.spbguru.ru/uploads/news/"
    "sdana-pervaya-ocheredy-zhk-belart_l.jpg"
)
EP2D_PHOTO = (
    "https://sdelanounas.ru/i/d/3/d/f_"
    "d3d3LnRtaG9sZGluZy5ydS91cGxvYWQvaWJsb2NrLzJlNC8yZTQyN2M3MTJmM2Q4"
    "MDA4YTI0OTU1ZGI4NDc5N2UxOC5qcGc%3D.jpeg"
)

ROOFS = [
    {
        "name": "Триумф-Палас",
        "prim": 55,
        "xp": 50,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/5/5d/Moscow_"
            "05-2017_img42_Triumph_Palace.jpg/960px-Moscow_05-2017_img42_"
            "Triumph_Palace.jpg"
        ),
    },
    {
        "name": "Five Towers",
        "prim": 60,
        "xp": 56,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            "https://pronovostroy.ru/uploads/monthly_04_2026/"
            "post-123281-0-35450100-1776753684.jpg"
        ),
    },
    {
        "name": "Высотное здание на Кудринской площади",
        "prim": 60,
        "xp": 68,
        "min_level": 2,
        "last_level": 4,
        "photo": "photos/photo_1132339_0.jpg",
    },
    {
        "name": "Главное здание МГУ",
        "prim": 70,
        "xp": 72,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/9/9c/Moscow_"
            "State_University.jpg/960px-Moscow_State_University.jpg"
        ),
    },
    {
        "name": "Останкинская телебашня",
        "prim": 85,
        "xp": 104,
        "min_level": 9,
        "last_level": 1000,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/8/8a/"
            "Ostankino_Tower%2C_2015.JPG/960px-Ostankino_Tower%2C_2015.JPG"
        ),
    },
    {
        "name": "Neva Towers",
        "prim": 65,
        "xp": 62,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            "https://upload.wikimedia.org/wikipedia/commons/0/05/Neva_Towers_"
            "2022.jpg"
        ),
    },
    {
        "name": "Высотное здание на Котельнической набережной",
        "prim": 50,
        "xp": 44,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/3/3f/"
            "MoskauWohnhausKotelnitscheskaja-Uferstrasse.JPG/"
            "960px-MoskauWohnhausKotelnitscheskaja-Uferstrasse.JPG"
        ),
    },
    {
        "name": "Башня «Федерация»",
        "prim": 75,
        "xp": 80,
        "min_level": 8,
        "last_level": 1000,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/2/21/"
            "%D0%91%D0%B0%D1%88%D0%BD%D1%8F_"
            "%D1%84%D0%B5%D0%B4%D0%B5%D1%80%D0%B0%D1%86%D0%B8%D1%8F_2018.jpg/"
            "960px-%D0%91%D0%B0%D1%88%D0%BD%D1%8F_"
            "%D1%84%D0%B5%D0%B4%D0%B5%D1%80%D0%B0%D1%86%D0%B8%D1%8F_2018.jpg"
        ),
    },
    {
        "name": "Здание Президиума РАН",
        "prim": 45,
        "xp": 38,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/3/37/"
            "Ras-praesidium-2013-dsc08095.jpg/"
            "960px-Ras-praesidium-2013-dsc08095.jpg"
        ),
    },
    {
        "name": "Шуховская башня",
        "prim": 60,
        "xp": 58,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            "https://s0.rbk.ru/v6_top_pics/media/img/8/81/"
            "347799590785818.jpeg"
        ),
    },
    {
        "name": "Спасская башня",
        "prim": 75,
        "xp": 80,
        "min_level": 8,
        "last_level": 1000,
        "photo": "https://grafoman.site/content/images/old/0/59404559.jpg",
    },
    {
        "name": "ЖК «Академ-Палас»",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            "https://s0.rbk.ru/v6_top_pics/media/img/7/05/"
            "347586427415057.jpeg"
        ),
    },
    {
        "name": "One Tower",
        "prim": 60,
        "xp": 56,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            "https://moscow-city.guide/upload/iblock/47b/"
            "47b464b2c1f08e966725540b57eea003.jpg"
        ),
    },
    {
        "name": "Capital Towers",
        "prim": 65,
        "xp": 62,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/Moscow_"
            "Capital_Towers_Residential_Complex_2026-02-17_7298.jpg/"
            "960px-Moscow_Capital_Towers_Residential_Complex_2026-02-17_"
            "7298.jpg"
        ),
    },
    {
        "name": "Level Звенигородская",
        "prim": 45,
        "xp": 38,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            "https://rusdevelopers.ru/uploads/imperavi/69f9adf6569ca.webp"
        ),
    },
    {
        "name": "Дом компании «Зингер»",
        "prim": 35,
        "xp": 28,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/1/16/Singer_"
            "House_SPB_01.jpg/960px-Singer_House_SPB_01.jpg"
        ),
    },
    {
        "name": "Радиомачта ШАРРТ-257",
        "prim": 40,
        "xp": 34,
        "min_level": 4,
        "last_level": 7,
        "photo": "https://photos.wikimapia.org/p/00/06/96/93/77_big.jpg",
    },
    {
        "name": "Казанский собор",
        "prim": 45,
        "xp": 38,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/2/24/Kazan_"
            "Cathedral_Saint_Petersburg.jpg/960px-Kazan_Cathedral_Saint_"
            "Petersburg.jpg"
        ),
    },
    {
        "name": "Петропавловская крепость",
        "prim": 40,
        "xp": 32,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/1/17/"
            "RUS-2016-Aerial-SPB-Peter_and_Paul_Fortress_02.jpg/"
            "960px-RUS-2016-Aerial-SPB-Peter_and_Paul_Fortress_02.jpg"
        ),
    },
    {
        "name": "Арка Главного штаба",
        "prim": 80,
        "xp": 124,
        "min_level": 6,
        "last_level": 1000,
        "photo": "https://lifeglobe.net/x/entry/433/0_1077d_fa753579_XL_1.jpg",
    },
    {
        "name": "ЖК «Князь Александр Невский»",
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://cdn.spbguru.ru/uploads/flats/2013/"
            "kvartry-v-knjaz-aleksandr-nevskij-1699.jpg"
        ),
    },
    {
        "name": "ЖК «Пётр Великий»",
        "prim": 35,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://cdn.spbguru.ru/uploads/flats/2445/"
            "kvartry-v-petr-velikij-i-ekaterina-velikaja-1494347809.3216_.jpg"
        ),
    },
    {
        "name": "ЖК «Кремлёвские звёзды»",
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://images.mlabspb.ru/uploads/04/2c/"
            "042c03d667e596bf52ef250c40c57d10.jpg"
        ),
    },
    {
        "name": "ЖК «БелАрт»",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": BELART_PHOTO,
    },
    {
        "name": "ЖК «Аврора»",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            "https://static.sobaka.ru/images/image/01/95/78/21/_"
            "normal.jpg?v=1743605375"
        ),
    },
    {
        "name": "Башня мясокомбината «Самсон»",
        "prim": 50,
        "xp": 44,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            "https://kirill-kravchenko.narod.ru/werksdenkmal/gebiet_moskva/"
            "23/St_3.jpg"
        ),
    },
    {
        "name": "Leader Tower",
        "prim": 55,
        "xp": 50,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            "https://media.kudago.com/images/place/47/c4/"
            "47c4d7b4a6070775abf0bf8b3ff86794.jpg"
        ),
    },
    {
        "name": "Лахта Центр",
        "prim": 100,
        "xp": 180,
        "min_level": 10,
        "last_level": 1000,
        "photo": (
            "https://hips.hearstapps.com/hmg-prod/images/"
            "view-of-the-462m-tall-tower-of-lakhta-centre-a-news-photo-105501"
            "5810-1557162048.jpg?crop=0.463xw%3A1.00xh%3B0.311xw%2C0&resize=9"
            "80%3A%2A"
        ),
    },
    {
        "name": "Санкт-Петербургская телебашня",
        "prim": 80,
        "xp": 96,
        "min_level": 8,
        "last_level": 1000,
        "photo": (
            "https://www.fiesta.ru/uploads/slider_image/image/9216/v880_"
            "20131115T200908_01.jpg"
        ),
    },
    {
        "name": "Церковь Святой великомученицы Екатерины",
        "prim": 35,
        "xp": 28,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://globus.aquaviva.ru/upload/iblock/c6b/khram_sv_vmts_"
            "ekateriny_na_vasilevskom_ostrove_30_12_2017.jpg"
        ),
    },
    {
        "name": "AZIMUT Сити Отель Санкт-Петербург",
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://peptidspb.ru/image/catalog/Statii/15let/"
            "ef52dc1c8122848e84b0d4c9f2b4ebc4.jpg"
        ),
    },
    {
        "name": "ЖК «Морская рапсодия»",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            "https://images.mlabspb.ru/uploads/c4/27/"
            "c4275b4ccd2003148f5ee2fd5ab76640.jpg"
        ),
    },
    {
        "name": "Golden City",
        "prim": 40,
        "xp": 32,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://prorus.ru/files/642/310a3eb2e0/11_Golden_City_result.jpg"
        ),
    },
    {
        "name": "ЖК «Барселона»",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            "https://kanoner.com/pics/2020/03/"
            "ulyca-lensoveta-dom-87-korpus-3-zhyloj-dom.jpg"
        ),
    },
    {
        "name": "Башня городской думы",
        "prim": 40,
        "xp": 32,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://peterburg.center/sites/default/files/lrm_export_"
            "1766175557389534_20200318_100657602.jpeg"
        ),
    },
    {
        "name": "Витебский вокзал",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            "https://peterburg.center/sites/default/files/depositphotos_"
            "vitebskiy_vokzal._chasovaya_bashnya.jpg"
        ),
    },
    {
        "name": "ЖК «Граф Орлов»",
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            "https://cdn.spbguru.ru/uploads/news/"
            "dostroen-zhk-graf-orlov-moskovskijj-pervaya-liniya_l.jpg"
        ),
    },
    {
        "name": "ЖК «Дефанс»",
        "prim": 55,
        "xp": 50,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            "https://www.spbgasu.ru/upload/resize_cache/iblock/078/"
            "j1be2cr8fmdbsnzqag5dtrp32aecqy6b/1000_9999_1/"
            "%D0%96%D0%9A%20%C2%AB%D0%94%D0%B5%D1%84%D0%B0%D0%BD%D1%81%C2%BB."
            "JPG"
        ),
    },
    {
        "name": "Театр имени Андрея Миронова",
        "prim": 40,
        "xp": 30,
        "min_level": 2,
        "last_level": 5,
        "photo": "https://rossaprimavera.ru/static/files/1cac1797c5f8.jpg",
    },
    {
        "name": "ЖК «Империал»",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": "https://kanoner.com/pics/2014/10/ymperyal-s-moskovskoho.jpg",
    },
    {
        "name": "Vokzal 1853",
        "prim": 15,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            "https://4traveler.me/sites/default/files/user_images/travel/"
            "St.pt/2024/spb_varshav/DSC05823.jpg"
        ),
    },
    {
        "name": "Смольный собор",
        "prim": 60,
        "xp": 56,
        "min_level": 6,
        "last_level": 1000,
        "photo": "https://s4.fotokto.ru/photo/full/448/4484974.jpg",
    },
    {
        "name": "Александро-Невская лавра",
        "prim": 50,
        "xp": 44,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            "https://media.foma.ru/2013/04/"
            "1920px-RUS-2016-Aerial-SPB-Alexander_Nevsky_Lavra.jpg"
        ),
    },
    {
        "name": "Санкт-Петербургский государственный технологический институт",
        "prim": 25,
        "xp": 20,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            "https://edu-inform.ru/upload/iblock/b60/"
            "b60f844f6d5faf2592b42f8d88c31827.jpg"
        ),
    },
    {
        "name": "ЖК «Юнтоловская перспектива»",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            "https://cdn.spbguru.ru/uploads/flats/2741/"
            "kvartry-v-zhk-juntolovskaja-perspektiva-1477403277.577_.jpg"
        ),
    },
    {
        "name": "ЖК «Прагма Сити»",
        "prim": 50,
        "xp": 44,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            "https://cdn.pronovostroy.ru/object/2016-12-22/"
            "585b933393c0a550449e129f/images/6107a18fa5a3f.jpg"
        ),
    },
    {
        "name": "ТРЦ «Галерея»",
        "prim": 15,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            "https://fileshare.kaverafisha.ru/storage/origin/2024/03/19/__"
            "d92bdbda675a143577777ba1e176b891.webp"
        ),
    },
    {
        "name": "ТРЦ «Питерлэнд»",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            "https://dpru.obs.ru-moscow-1.hc.sbercloud.ru/images/article/"
            "2025/09/08/a760fbae-5119-4442-af06-b718aeb7f8fb.jpg"
        ),
    },
    {
        "name": "ЖК Дом на Беговой",
        "prim": 60,
        "xp": 32,
        "min_level": 0,
        "last_level": 1000,
        "photo": BEGOVOY_PHOTO,
    },
    {
        "name": "Eniteo — 46-этажная башня",
        "prim": 70,
        "xp": 72,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            "https://filestock-m.ru/import/msk/2209/800x600_"
            "64c616c0f124bf4c4085f20dfef0a420.jpg"
        ),
    },
    {
        "name": "Eniteo — 44-этажная башня",
        "prim": 70,
        "xp": 78,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            "https://filestock-m.ru/import/msk/2209/800x600_"
            "64c616c0f124bf4c4085f20dfef0a420.jpg"
        ),
    },
]

ROOFS += ROOFERSKIY_ROOFS

TRAINS = [
    {
        "name": "Сапсан",
        "prim": 75,
        "xp": 80,
        "min_level": 8,
        "last_level": 1000,
        "photo": (
            "https://upload.wikimedia.org/wikipedia/commons/0/00/Siemens_"
            "Velaro_in_Saint_Petersburg.jpg"
        ),
    },
    {
        "name": "Ласточка",
        "prim": 35,
        "xp": 28,
        "min_level": 2,
        "last_level": 8,
        "photo": "https://russianplanes.net/images/to276000/275559.jpg",
    },
    {
        "name": "ЭП2Д",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 5,
        "photo": EP2D_PHOTO,
    },
    {
        "name": "Финист",
        "prim": 55,
        "xp": 50,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            "https://sdelanounas.ru/i/c/2/r/d_"
            "c2RlbGFub3VuYXMucnUvdXBsb2Fkcy82LzAvNjA4MTc0MjM5MzUzNF9vcmlnLmpw"
            "ZWc_X19pZD0xNjczNTU%3D.webp"
        ),
    },
]

ABANDONMENTS = [
    {
        "name": "Заброшенное профессионально-техническое училище",
        "prim": 15,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": "photos/photo_1129331_0.jpg",
    },
    {
        "name": "Аквапарк «Вотервиль»",
        "prim": 60,
        "xp": 64,
        "min_level": 3,
        "last_level": 6,
        "photo": "photos/photo_1140206_0.jpg",
    },
    {
        "name": "СИЗО «Кресты»",
        "prim": 90,
        "xp": 152,
        "min_level": 8,
        "last_level": 1000,
        "photo": "photos/photo_1140231_0.jpg",
    },
    {
        "name": "Дом культуры моряков",
        "prim": 10,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": "photos/photo_1140233_0.jpg",
    },
    {
        "name": "Заброшенная лаборатория",
        "prim": 20,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": "photos/photo_1145717_0.jpg",
    },
    {
        "name": "Лаборатория",
        "prim": 50,
        "xp": 44,
        "min_level": 3,
        "last_level": 6,
        "photo": "photos/photo_1145747_0.jpg",
    },
    {
        "name": "Заброшенное КБ «Аметист»",
        "prim": 60,
        "xp": 60,
        "min_level": 4,
        "last_level": 7,
        "photo": "photos/photo_1148466_0.jpg",
    },
    {
        "name": "Заброшенный завод (вариант 1)",
        "prim": 90,
        "xp": 152,
        "min_level": 8,
        "last_level": 1000,
        "photo": "photos/photo_1151769_0.jpg",
    },
    {
        "name": "Заброшенная ТЭЦ",
        "prim": 60,
        "xp": 58,
        "min_level": 5,
        "last_level": 8,
        "photo": "photos/photo_1151980_0.jpg",
    },
    {
        "name": "Вертолётное училище",
        "prim": 60,
        "xp": 60,
        "min_level": 4,
        "last_level": 7,
        "photo": "photos/photo_1152350_0.jpg",
    },
    {
        "name": "Заброшенный научно-исследовательский институт",
        "prim": 40,
        "xp": 30,
        "min_level": 2,
        "last_level": 5,
        "photo": "photos/photo_1152433_0.jpg",
    },
    {
        "name": "Заброшенное 14-этажное здание",
        "prim": 10,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": "photos/photo_1152437_0.jpg",
    },
    {
        "name": "Заброшенная котельная (вариант 1)",
        "prim": 60,
        "xp": 60,
        "min_level": 4,
        "last_level": 7,
        "photo": "photos/photo_1152438_0.jpg",
    },
    {
        "name": "Заброшенный маяк",
        "prim": 10,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": "photos/photo_1152439_0.jpg",
    },
    {
        "name": "Заброшенный детский лагерь",
        "prim": 60,
        "xp": 64,
        "min_level": 3,
        "last_level": 6,
        "photo": "photos/photo_1152440_0.jpg",
    },
    {
        "name": "Заброшенный завод (вариант 2)",
        "prim": 50,
        "xp": 44,
        "min_level": 3,
        "last_level": 6,
        "photo": "photos/photo_1152441_0.jpg",
    },
    {
        "name": "Заброшенный химический комбинат",
        "prim": 80,
        "xp": 106,
        "min_level": 7,
        "last_level": 1000,
        "photo": "photos/photo_1152442_0.jpg",
    },
    {
        "name": "Заброшенная бумажная фабрика",
        "prim": 70,
        "xp": 78,
        "min_level": 6,
        "last_level": 1000,
        "photo": "photos/photo_1152444_0.jpg",
    },
    {
        "name": (
            "Заброшенный административно-бытовой корпус "
            "судостроительного завода"
        ),
        "prim": 90,
        "xp": 128,
        "min_level": 9,
        "last_level": 1000,
        "photo": "photos/photo_1152445_0.jpg",
    },
    {
        "name": "Заброшенный НИИ Вавилова",
        "prim": 60,
        "xp": 58,
        "min_level": 5,
        "last_level": 8,
        "photo": "photos/photo_1152470_0.jpg",
    },
    {
        "name": "Заброшенная обсерватория",
        "prim": 40,
        "xp": 30,
        "min_level": 2,
        "last_level": 5,
        "photo": "photos/photo_1152474_0.jpg",
    },
    {
        "name": "Законсервированный научно-исследовательский институт",
        "prim": 70,
        "xp": 78,
        "min_level": 6,
        "last_level": 1000,
        "photo": "photos/photo_1152528_0.jpg",
    },
    {
        "name": "Заброшенная экспериментальная ТЭЦ",
        "prim": 60,
        "xp": 56,
        "min_level": 6,
        "last_level": 1000,
        "photo": "photos/photo_1152529_0.jpg",
    },
    {
        "name": "Заброшенная котельная (вариант 2)",
        "prim": 20,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": "photos/photo_1152530_0.jpg",
    },
    {
        "name": "Заброшенный купеческий дом",
        "prim": 20,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": "photos/photo_1152531_0.jpg",
    },
    {
        "name": "Заброшенные сберегательные кассы",
        "prim": 30,
        "xp": 22,
        "min_level": 1,
        "last_level": 4,
        "photo": "photos/photo_1152532_0.jpg",
    },
    {
        "name": "Заброшенный Невский рынок",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 3,
        "photo": "photos/photo_1152533_0.jpg",
    },
]

SHELTERS = [
    {
        "name": "Бомбоубежище под воинской частью",
        "prim": 70,
        "xp": 78,
        "min_level": 6,
        "last_level": 1000,
        "photo": "photos/photo_1140230_0.jpg",
    },
    {
        "name": "Подземная лаборатория метрологии",
        "prim": 60,
        "xp": 64,
        "min_level": 3,
        "last_level": 8,
        "photo": "photos/photo_1140257_0.jpg",
    },
    {
        "name": "Противорадиационное укрытие",
        "prim": 70,
        "xp": 70,
        "min_level": 8,
        "last_level": 1000,
        "photo": "photos/photo_1145746_0.jpg",
    },
    {
        "name": "Заброшенное купольное убежище",
        "prim": 20,
        "xp": 14,
        "min_level": 0,
        "last_level": 4,
        "photo": "photos/photo_1152443_0.jpg",
    },
]
