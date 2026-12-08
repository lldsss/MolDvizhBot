"""Интерактивная подготовка записей игрового каталога."""

import json


def main() -> None:
    while True:
        try:
            item = {
                "name": input("Название: "),
                "prim": int(input("Шанс неудачи: ")),
                "xp": int(input("Очки: ")),
                "min_level": int(input("Минимальный уровень: ")),
                "last_level": int(input("Максимальный уровень: ")),
                "photo": input("Фото: "),
            }
        except EOFError:
            return
        except ValueError:
            print("Введите целое число. Повторите ввод объекта.")
            continue

        print(json.dumps(item, ensure_ascii=False) + ",")


if __name__ == "__main__":
    main()
