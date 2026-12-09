"""Каталог временных игровых усилений."""

from dataclasses import dataclass

ITEM_DURATION = 24 * 60 * 60


@dataclass(frozen=True)
class ShopItem:
    name: str
    price: int
    benefit: str
    cooldown: int = 0
    risk: int = 0
    level: int = 0

    def price_with_discount(self, percent: int) -> int:
        return max(1, self.price * (100 - percent) // 100)


SHOP_ITEMS = {
    "wrench": ShopItem(
        "Разводной ключ", 10, "Подбор объектов +1 ур", level=1
    ),
    "backpack": ShopItem("Рюкзак", 10, "Перерыв −5 мин", cooldown=300),
    "boltorez": ShopItem("Болторез", 20, "Перерыв −10 мин", cooldown=600),
    "bolgarka": ShopItem("Болгарка", 40, "Перерыв −20 мин", cooldown=1200),
    "balaklava": ShopItem("Балаклава", 15, "Риск −20 процентных пунктов", risk=20),
    "listik": ShopItem(
        "Листик с залазами", 15, "Подбор объектов +2 ур", level=2
    ),
}
