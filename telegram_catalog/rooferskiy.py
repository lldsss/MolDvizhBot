"""Крыши из RooferskiyBot с очками и уровнями MolDvizhBot.

Уровень открытия учитывает этажность и исходный риск. Награды по уровням
подобраны с учётом риска и штрафа за неудачу в MolDvizhBot.
"""

ROOFERSKIY_ROOFS = [
    {
        "name": 'ЖК Лосиный Остров',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            'https://avatars.mds.yandex.net/get-altay/13754922/2a00000191bd7497f7ca9d0392'
            'c369c988b3/XXXL'
        ),
    },
    {
        "name": 'панельку-1',
        "prim": 15,
        "xp": 12,
        "min_level": 0,
        "last_level": 3,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/271828/pub_651f59f73a21c739e60819d2'
            '_65208b76c385843dfe9382b0/scale_1200'
        ),
    },
    {
        "name": 'панельку-2',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/3362051/pub_5f93d32da81c50318e5ee03'
            '2_5f94057ba81c50318ea16bd3/scale_1200'
        ),
    },
    {
        "name": 'панельку-3',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/271828/pub_66cf0086657cb751810ebb2d'
            '_66cf3a027c699b4584b15053/scale_1200'
        ),
    },
    {
        "name": 'панельку-4',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://upload.wikimedia.org/wikipedia/commons/e/ea/%D0%9C%D0%BE%D1%81%D0%BA'
            '%D0%B2%D0%B0%2C_%D0%9E%D1%80%D0%B5%D1%85%D0%BE%D0%B2%D1%8B%D0%B9_%D0%B1%D1%8'
            '3%D0%BB%D1%8C%D0%B2%D0%B0%D1%80_18%2C_%D0%9A%D0%9E%D0%9F%D0%AD_%D0%BD%D0%BE%'
            'D1%87%D1%8C%D1%8E_%2816165437657%29.jpg'
        ),
    },
    {
        "name": 'ЖК Богородский',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": 'https://smolotka.urbanus.ru/uploads/photo/original/zhk/17/17-img-0.jpg',
    },
    {
        "name": 'Wellton Towers',
        "prim": 60,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/i?id=05a7744e7be02962a5c085b02e644ced_l-83130'
            '48-images-thumbs&n=13'
        ),
    },
    {
        "name": 'Will Towers',
        "prim": 60,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/get-altay/13474366/2a00000193cee1e5d8dc799dd4'
            'daf6e776a3/orig'
        ),
    },
    {
        "name": 'Москва-Сити, Moscow Towers',
        "prim": 70,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://spbdnevnik.ru/uploads/block/image/1184587/__medium_dbc551527d194'
            '0823275929cdbe61238.jpg.jpg'
        ),
        "legacy_photo": (
            'https://upload.wikimedia.org/wikipedia/commons/thumb/c/c3/Moscow_City_at'
            '_night%2C_2024_01.jpg/2560px-Moscow_City_at_night%2C_2024_01.jpg'
        ),
    },
    {
        "name": 'Москва-Сити, Башня 2000',
        "prim": 70,
        "xp": 56,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            'https://upload.wikimedia.org/wikipedia/commons/thumb/c/c8/Tower_2000_in_Mosc'
            'ow.jpg/1280px-Tower_2000_in_Moscow.jpg'
        ),
    },
    {
        "name": 'ЖК Континенталь',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            'https://upload.wikimedia.org/wikipedia/commons/thumb/6/60/%D0%9A%D0%BE%D0%BD'
            '%D1%82%D0%B8%D0%BD%D0%B5%D0%BD%D1%82%D0%B0%D0%BB%D1%8C_.jpg/1920px-%D0%9A%D0'
            '%BE%D0%BD%D1%82%D0%B8%D0%BD%D0%B5%D0%BD%D1%82%D0%B0%D0%BB%D1%8C_.jpg'
        ),
    },
    {
        "name": 'ЖК Upside Towers',
        "prim": 60,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/get-altay/14922087/2a00000195f71647c05807cba0'
            'b29ff85df7/XXXL'
        ),
    },
    {
        "name": 'Два Капитана',
        "prim": 37,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            'https://core-pht-proxy.maps.yandex.ru/v1/photos/download?photo_id=ekCTd5I0ll'
            'GflPCuzGl&image_size=XXXL'
        ),
    },
    {
        "name": 'ЖК Алые Паруса (мини корпус)',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            'https://core-pht-proxy.maps.yandex.ru/v1/photos/download?photo_id=7Yy9b309su'
            'kHhMU7GE0haw&image_size=XXXL'
        ),
    },
    {
        "name": 'ЖК Алые Паруса (биг корпус)',
        "prim": 90,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://core-pht-proxy.maps.yandex.ru/v1/photos/download?photo_id=7Yy9b309su'
            'kHhMU7GE0haw&image_size=XXXL'
        ),
    },
    {
        "name": 'ЖК Мод',
        "prim": 70,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://mir-s3-cdn-cf.behance.net/project_modules/max_1200/ae4241124464165.6'
            '1044b7278017.jpg'
        ),
    },
    {
        "name": 'ЖК Триколор',
        "prim": 70,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://img.dmclk.ru/vitrina/owner/71/0b/710b8a3b645345308a8850fb588033ec.jp'
            'g'
        ),
    },
    {
        "name": 'ЖК Полар',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            'https://cdn.pronovostroy.ru/object/2022-05-06/62750bfb9e5d6d0848535387/image'
            's/67076b0ba252c.jpg'
        ),
    },
    {
        "name": 'ЖК Дом на Мосфильмоской',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            'https://upload.wikimedia.org/wikipedia/commons/thumb/8/8f/Moscow_HouseOnMosf'
            'ilmofskaya.jpg/1920px-Moscow_HouseOnMosfilmofskaya.jpg'
        ),
    },
    {
        "name": 'ЖК Эдельвейс',
        "prim": 44,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/1708669/pub_5e7b949ec59f1a4f846c2a2'
            'c_5e7ba1f8ae428b2874dd8fd2/scale_1200'
        ),
    },
    {
        "name": 'ЖК Д1',
        "prim": 70,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/get-altay/7723428/2a0000018f0ac5a064329ce9663'
            '7ab8377ab/orig'
        ),
    },
    {
        "name": 'ЖК Дом в Сокольниках',
        "prim": 80,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://www.restate.ru/attachment/0d22934b8ad51181ca5f29ef79128d7e6205f1'
            'ce/proportional/1024x644/1.JPG'
        ),
        "legacy_photo": (
            'https://upload.wikimedia.org/wikipedia/commons/thumb/4/4e/Dom_Sokolniki.'
            'jpg/1563px-Dom_Sokolniki.jpg'
        ),
    },
    {
        "name": 'ЖК Arco Di Sole',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://img.dmclk.ru/vitrina/owner/77/d4/77d4bf3d267740a283e8f96aff3c85f0.jp'
            'g'
        ),
    },
    {
        "name": 'ЖК Наследие',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://cdn.dash.ww.estate/storage/uploads/complexes/1052/project_files/'
            'image/17425006771621955850_1_1764587422.jpg'
        ),
        "legacy_photo": (
            'https://pereplan-one.ru/assets/lib/2019/05/30/NASLEDIE.jpg'
        ),
    },
    {
        "name": 'Москва-Сити, Федерация (Восток)',
        "prim": 90,
        "xp": 116,
        "min_level": 9,
        "last_level": 1000,
        "photo": (
            'https://architizer-prod.imgix.net/media/mediadata/uploads/1544790032420_phot'
            'o_by_Dmitry_Chistoprudov_small.jpg?w=1680&q=60&auto=format,compress&cs=strip'
        ),
    },
    {
        "name": 'Москва-Сити, Федерация (Запад)',
        "prim": 80,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://moscow-city.guide/upload/iblock/404/4043b8f2ea65b72673f91b10bb52'
            '23ac.jpg'
        ),
        "legacy_photo": (
            'https://architizer-prod.imgix.net/media/mediadata/uploads/1544790032420_'
            'photo_by_Dmitry_Chistoprudov_small.jpg?w=1680&q=60&auto=format,compress&'
            'cs=strip'
        ),
    },
    {
        "name": 'Бурдж-Халифу',
        "prim": 95,
        "xp": 164,
        "min_level": 10,
        "last_level": 1000,
        "photo": 'https://i.pinimg.com/originals/78/10/aa/7810aa74399512536f36e25bc39a9a3e.jpg',
    },
    {
        "name": 'Москва-Сити, Эволюция',
        "prim": 80,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/i?id=47bc946beb943dcf026879584f379355_l-52430'
            '09-images-thumbs&n=13'
        ),
    },
    {
        "name": 'ЖК Эко',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": 'https://img.dni.ru/files/orig/e/a/o/eaoq63u1wbktndz.jpg',
    },
    {
        "name": 'ЖК Соколиный Форт',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": 'https://smartpuls.ru/meizu/m6/fort.jpg',
    },
    {
        "name": 'ЖК Union Park',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            'https://www.arendator.ru/data/photos/objects/33/33918/abc-photo-32873580_128'
            '0x0.jpg'
        ),
    },
    {
        "name": 'НИИ Дельту',
        "prim": 30,
        "xp": 18,
        "min_level": 1,
        "last_level": 5,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/271828/pub_6875c48d38431351d2746a17'
            '_6875c6dc7627846b3d29e816/scale_1200'
        ),
    },
    {
        "name": 'ЖК Преображение',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            'https://avatars.mds.yandex.net/get-verba/1540742/2a0000017984454243a6fb8b6c1'
            '255983abc/realty_large'
        ),
    },
    {
        "name": 'ЖК Авеню 77',
        "prim": 37,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            'https://avatars.mds.yandex.net/get-altay/14922087/2a000001950dc778f9201297a4'
            'e7a7cc1720/orig'
        ),
    },
    {
        "name": 'ЖК Level Мичуринский',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            'https://mir-s3-cdn-cf.behance.net/project_modules/2800_opt_1/90795a145632417'
            '.62a1ae881454b.jpg'
        ),
    },
    {
        "name": 'ЖК Level Причальный',
        "prim": 30,
        "xp": 24,
        "min_level": 2,
        "last_level": 5,
        "photo": (
            'https://cdn.pronovostroy.ru/object/2020-04-29/5ea9442950bd2617df7d0292/image'
            's/60a6d7c11c597.jpg'
        ),
    },
    {
        "name": 'ЖК Level Южнопортовая',
        "prim": 66,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/get-vertis-journal/4080458/realty_large.w'
            'ebp_1772628131308/orig'
        ),
        "legacy_photo": (
            'https://cdn.novostroy.su/regions/u/b/g/box_orig/6644c5e83fa39.png'
        ),
    },
    {
        "name": 'ЖК Level Амурская',
        "prim": 60,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://mir-s3-cdn-cf.behance.net/project_modules/max_1200_webp/d4f89f526830'
            '83.5919664ab8c81.jpg'
        ),
    },
    {
        "name": 'ЖК Дом в Сосновой Роще',
        "prim": 70,
        "xp": 56,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            'https://avatars.mds.yandex.net/i?id=83edfc177767f8b4c2e6c68511e8d02c_l-55798'
            '71-images-thumbs&n=13'
        ),
    },
    {
        "name": 'ЖК Headliner',
        "prim": 80,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/1708265/pub_60f923bb046051231bb6d72'
            '7_610793c66e5fea7817abdad8/scale_1200'
        ),
    },
    {
        "name": 'ЖК Серебряный Берег',
        "prim": 80,
        "xp": 74,
        "min_level": 6,
        "last_level": 1000,
        "photo": (
            'https://pl-images.storage.yandexcloud.net/large/default/0028/73/28b0bef0c151'
            '98d9e439d9921cfbd14f45d36b29.jpg'
        ),
    },
    {
        "name": 'ЖК Маршал',
        "prim": 23,
        "xp": 18,
        "min_level": 1,
        "last_level": 4,
        "photo": (
            'https://novostroev.ru/upload/medialibrary/199/marshal_kolonka_1.jpg'
        ),
        "legacy_photo": (
            'https://skvartiroy.ru/wp-content/uploads/2020/04/774879_e28d42306f455b78'
            'e7823d057ccdfbed-scaled.jpg'
        ),
    },
    {
        "name": 'ЖК Пресня Сити',
        "prim": 60,
        "xp": 56,
        "min_level": 5,
        "last_level": 8,
        "photo": 'https://i.pinimg.com/originals/0d/81/b3/0d81b32730167d686a8f62af72ac9509.jpg',
    },
    {
        "name": 'ЖК Prime Park',
        "prim": 44,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://avatars.dzeninfra.ru/get-ynews/1629316/bf74dcfe497b403c9b712fcd113db'
            '4c6/563x304'
        ),
    },
    {
        "name": 'БЦ iCITY',
        "prim": 80,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://s0.rbk.ru/v6_top_pics/media/img/0/21/756282457438210.jpg'
        ),
        "legacy_photo": (
            'https://rentavik.ru/upload/gallery/21f/1069571185-6.jpg'
        ),
    },
    {
        "name": 'ЖК Воробьёвы Горы (биг)',
        "prim": 90,
        "xp": 90,
        "min_level": 7,
        "last_level": 1000,
        "photo": (
            'https://xn--f1ai.xn--80adxhks/images/Vorobyovy-gory/01.jpg'
        ),
        "legacy_photo": (
            'https://cs2.megabaz.ru/74/69eacb504252.jpg'
        ),
    },
    {
        "name": 'ЖК Событие-4',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 1000,
        "photo": (
            'https://stage-1.donstroy.moscow/upload/iblock/cbe/wv5ulk0nq82n0vnc9oj1qh'
            'lz9yty8ffn.JPG'
        ),
        "legacy_photo": (
            'https://static.mk.ru/upload/entities/2023/08/03/07/articles/facebookPict'
            'ure/b8/96/f7/db/b429730dff7df1e4d04cce9ea07ebd37.jpg'
        ),
    },
    {
        "name": 'ЖК Hide',
        "prim": 60,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": 'https://i.archi.ru/i/650/338982.jpg',
    },
    {
        "name": 'ЖК Маяк',
        "prim": 44,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://novostroika77.ru/assets/cities/moscow/houses/sk-mayak/zhk-mayak/1-0.'
            'jpg'
        ),
    },
    {
        "name": 'ЖК Режиссёр',
        "prim": 51,
        "xp": 56,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/3956291/pub_6197a5441db02242cc673ab'
            'a_6197a6ed01f81b1a18cf718c/scale_1200'
        ),
    },
    {
        "name": 'ЖК Елена',
        "prim": 70,
        "xp": 56,
        "min_level": 5,
        "last_level": 8,
        "photo": (
            'https://avatars.dzeninfra.ru/get-zen_doc/271828/pub_6762bd16d8fb625d81a49e95'
            '_6762c77ad8fb625d81b79d37/scale_1200'
        ),
    },
    {
        "name": 'ЖК Архитектор',
        "prim": 60,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://cdn.pronovostroy.ru/object/2020-08-26/5f460d0b50bd26705156d9d2/image'
            's/61268422b40fb.jpg'
        ),
    },
    {
        "name": 'ЖК Измайловский',
        "prim": 40,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": 'https://i.pinimg.com/originals/f7/e4/5b/f7e45beb9ad93dff3daf2f6893b5a5f3.jpg',
    },
    {
        "name": 'ЖК Сидней Сити (с шариком)',
        "prim": 44,
        "xp": 42,
        "min_level": 4,
        "last_level": 7,
        "photo": (
            'https://afystatic.ru/files/pbb/full/6/65/65f235b403fe2de0282fb3080081019701.'
            'jpeg'
        ),
    },
    {
        "name": 'ЖК Событие-3',
        "prim": 37,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": (
            'https://img.m2.ru/i/s1200x1200/m2-pht/cf8c42e/55ec868d/a797cf4e-91b2-459'
            '0-936e-00d8d0d66061/origin'
        ),
        "legacy_photo": (
            'https://i.yapx.ru/a9B0V.jpg'
        ),
    },
    {
        "name": 'Живописный мост',
        "prim": 37,
        "xp": 30,
        "min_level": 3,
        "last_level": 6,
        "photo": 'https://krylatskoe.com/wp-content/uploads/2020/02/kartinka-4-arka.jpg',
    },
]
