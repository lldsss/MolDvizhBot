# MolDvizhBot

Telegram-игра для групп. Команды `/roof`, `/ride`, `/stalk` и `/dig`
дают очки по четырём направлениям. У них общий таймер. Команда `/me`
показывает статистику, `/level` — требования для повышения уровня,
`/top` — общий рейтинг, а `/promo КОД` активирует промокод.
Администратору доступны `/event`, `/add_promo КОД АКТИВАЦИИ ОЧКИ`
и `/delete_all_promo`.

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
read -rs 'BOT_TOKEN?Новый токен Telegram: '
export BOT_TOKEN
.venv-bot/bin/python main.py
```

Идентификаторы администратора, канала и разрешённых чатов заданы в
`bot/config.py`. Для проверки подписки дайте боту права администратора
в указанном канале. [Метод getChatMember](https://core.telegram.org/bots/api#getchatmember)

По умолчанию бот открывает `db.sqlite3` в папке проекта. При первом запуске
он обновляет схему существующей базы в транзакции. Для отдельной базы
задайте `BOT_DB_PATH` с путём к файлу SQLite.

## Проверка

```sh
.venv-bot/bin/python -m unittest discover -v
```

Тесты запускают обработчики с имитацией Telegram API и используют временные
базы SQLite.
