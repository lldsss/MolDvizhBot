# MolDvizhBot

Telegram-игра для групп. Команды `/roof`, `/ride`, `/stalk` и `/dig`
дают очки по четырём направлениям. У них общий таймер. Команда `/me`
показывает статистику, `/level` — требования для повышения уровня,
`/top` — общий рейтинг, а `/promo КОД` активирует промокод.
Администратору доступны `/event`, `/add_promo КОД АКТИВАЦИИ ОЧКИ`
и `/delete_all_promo`. Версию бота показывает команда `/version` или
кнопка «Версия бота» в меню `/event`.

## Коллекция, рейтинг и уровни

Каждое первое выпадение объекта пополняет коллекцию, в том числе при
неудачном ходе. В `/me` виден общий счётчик. Команда `/collection` показывает
прогресс по направлениям, а `/collection ride` — список поездов с отметками.
Коллекция сохраняется при повышении уровня.

`/top chat` показывает десять игроков с наибольшей суммой очков за ходы и
промокоды в текущей группе. Штрафы вычитаются. Этот счёт ведётся со дня
обновления и сохраняется при повышении уровня. Коллекция также заполняется
с новых ходов. В `/level` по каждому направлению видны текущие очки, цель
и остаток, а рядом с обязательным объектом — команда для его поиска.

## Редактор объектов

Администратор открывает `/object` или кнопку «Редактор объектов» в `/event`.
Введите категорию и название. Для изменения существующей карточки используйте
её точное название из коллекции. Введите награду, риск и диапазон уровней,
затем отправьте фото или знак `-`, чтобы сохранить прежнее. При создании
карточки знак `-` пропускает фото. Слова «без фото» удаляют прежнее фото. Проверьте предпросмотр и нажмите
«Сохранить». Запись сразу участвует в игре на указанных уровнях.
Команда `/cancel` закрывает черновик.

## Запуск

В проекте используется Python 3.11 или новее. Для установки в чистой копии
проекта выполните команды из его корневой папки.

```sh
python3 -m venv .venv-bot
.venv-bot/bin/python -m pip install -r requirements.txt
```

Прежний токен хранился в исходниках. Отзовите его в @BotFather и выдайте
боту новый. Для локального запуска в zsh следующая команда прочитает токен
со скрытым вводом. На сервере задайте `BOT_TOKEN` в окружении службы.
[Управление токенами Telegram](https://core.telegram.org/bots/features#generating-an-authentication-token)

```zsh
read -rs 'BOT_TOKEN?Токен Telegram: '
read -r 'BOT_ADMIN_ID?Telegram ID администратора: '
export BOT_TOKEN BOT_ADMIN_ID
.venv-bot/bin/python main.py
```

`BOT_ADMIN_ID` принимает числовой Telegram ID аккаунта администратора.
Если оставить переменную пустой, административные команды будут недоступны.
Идентификаторы канала и разрешённых групп заданы в `bot/config.py`.
Для проверки подписки дайте боту права администратора в указанном канале.
[Метод getChatMember](https://core.telegram.org/bots/api#getchatmember)

При локальном запуске бот открывает `db.sqlite3` в папке проекта. При первом запуске
он обновляет схему существующей базы в транзакции. Для отдельной базы
задайте `BOT_DB_PATH` с путём к файлу SQLite.

## Установка на Bothost

1. Создайте Telegram-бота в панели Bothost. Выберите Python и aiogram,
   укажите Git URL `https://github.com/lldsss/MolDvizhBot.git`, ветку `main`
   и главный файл `main.py`. Проект использует Python 3.11+ и long polling.
   Зависимости устанавливаются из `requirements.txt`.
2. В поле Bot Token введите действующий токен от @BotFather. Bothost передаст
   его боту как `BOT_TOKEN`. В разделе «Переменные окружения» задайте
   `BOT_ADMIN_ID` (ваш числовой Telegram ID) и
   `BOT_DB_PATH=/app/data/db.sqlite3`.
3. Проверьте, что тариф предоставляет постоянное хранилище для `/app/data`.
   В контейнере с проектом в `/app` бот по умолчанию использует эту папку.
   Уровни, очки, коллекции, промокоды и изменения объектов хранятся вместе
   в файле `db.sqlite3`.
4. Для переноса прогресса остановите прежнего бота и загрузите актуальный
   снимок SQLite через файловый менеджер Bothost. Откройте папку `data` и
   положите в неё **файл** `db.sqlite3`. Во время переноса бот на Bothost
   тоже должен быть остановлен. Если в папке уже есть действующая база,
   скачайте её резервную копию перед заменой. Для новой игры этот шаг
   можно пропустить.
5. Запустите бота. С аккаунта администратора проверьте `/version`.
   В разрешённой группе откройте `/me` и `/collection` до и после
   перезапуска, чтобы проверить сохранение прогресса.

[Создание бота на Bothost](https://bothost.ru/docs/getting-started) ·
[Хранение базы](https://bothost.ru/docs/database-storage)

## Проверка

```sh
.venv-bot/bin/python -m unittest discover -v
```

Тесты запускают обработчики с имитацией Telegram API и используют временные
базы SQLite.

## Релиз 1.0 на Linux с systemd

Архив содержит приложение, тесты, 86 игровых карточек и 32 фотографии.
Остальные фото бот запрашивает по ссылкам. Если Telegram отклоняет фото,
игрок получает результат хода текстом. Для long polling серверу нужен
исходящий HTTPS-доступ к Telegram. Входящий порт открывать не требуется.

Для первой установки загрузите `MolDvizhBot-1.0.tar.gz` на сервер.
Команды рассчитаны на Linux с systemd, Python 3.11+ и модулем venv.

```sh
sudo useradd --system --user-group --home-dir /var/lib/moldvizhbot --shell /usr/sbin/nologin moldvizhbot
sudo install -d -m 0755 /opt/moldvizhbot
sudo tar --no-same-owner -xzf MolDvizhBot-1.0.tar.gz -C /opt/moldvizhbot
cd /opt/moldvizhbot
sudo python3 -m venv .venv-bot
sudo .venv-bot/bin/python -m pip install -r requirements.txt
.venv-bot/bin/python -m pip check
.venv-bot/bin/python -m unittest discover -v
sudo install -m 0644 deploy/moldvizhbot.service /etc/systemd/system/
sudo touch /etc/moldvizhbot.env
sudo chmod 0600 /etc/moldvizhbot.env
sudoedit /etc/moldvizhbot.env
```

Запишите в файл две строки, подставив действующий токен и числовой ID.

```ini
BOT_TOKEN=ваш_токен
BOT_ADMIN_ID=ваш_числовой_id
```

**Если переносите действующую игру**, остановите старого бота перед
копированием. На исходной машине создайте снимок командой
`sqlite3 db.sqlite3 ".backup 'moldvizh-backup.sqlite3'"` из каталога базы.
Сохраните этот снимок для отката и передайте его отдельно на сервер.
Перед первым запуском службы установите снимок в каталог данных.

```sh
sudo install -d -m 0700 -o moldvizhbot -g moldvizhbot /var/lib/moldvizhbot
sudo install -m 0600 -o moldvizhbot -g moldvizhbot moldvizh-backup.sqlite3 /var/lib/moldvizhbot/db.sqlite3
```

Для новой игры база создаётся автоматически. При переходе с другой службы
остановите прежний процесс polling. Если бот раньше использовал webhook,
отключите его через метод deleteWebhook, сохранив ожидающие обновления.

```sh
sudo systemd-analyze verify /etc/systemd/system/moldvizhbot.service
sudo systemctl daemon-reload
sudo systemctl enable --now moldvizhbot
sudo systemctl status moldvizhbot --no-pager
sudo journalctl -u moldvizhbot -n 50 --no-pager
```

После запуска отправьте `/start` и `/me` в разрешённой группе с подписанного
аккаунта. Проверьте `/version` с аккаунта администратора. При обновлении
останавливайте службу, сохраняйте свежий снимок базы и заменяйте файлы
в `/opt/moldvizhbot`. После установки зависимостей запустите службу снова.
