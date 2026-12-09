"""Хранение счетов и выдача оплаченных усилений."""

from secrets import token_hex
from time import time

from bot.items import ITEM_DURATION, SHOP_ITEMS
from database.base import transaction

CHECKOUT_WINDOW = 600


class ShopPriceChanged(Exception):
    """The price on the confirmation button is no longer current."""


def _discounts(connection) -> dict[str, int]:
    return dict(connection.execute("SELECT item, percent FROM shop_discounts"))


@transaction()
def get_discounts(connection) -> dict[str, int]:
    return _discounts(connection)


@transaction(write=True)
def set_discount(connection, item_key: str, percent: int) -> None:
    if item_key not in SHOP_ITEMS or type(percent) is not int or not 0 <= percent <= 99:
        raise ValueError("Укажите предмет и скидку от 0 до 99%")
    if percent == 0:
        connection.execute("DELETE FROM shop_discounts WHERE item = ?", (item_key,))
        return
    connection.execute(
        """
        INSERT INTO shop_discounts (item, percent) VALUES (?, ?)
        ON CONFLICT(item) DO UPDATE SET percent = excluded.percent
        """,
        (item_key, percent),
    )


def active_items(connection, user_id: int, now: int) -> dict[str, int]:
    rows = connection.execute(
        """
        SELECT item, MAX(active_until) FROM star_orders
        WHERE user_id = ? AND active_until > ? AND refunded = 0
        GROUP BY item
        """,
        (user_id, now),
    )
    return dict(rows)


@transaction()
def get_active_items(connection, user_id: int) -> dict[str, int]:
    return active_items(connection, user_id, int(time()))


@transaction()
def shop_state(connection, user_id: int) -> tuple[dict[str, int], dict[str, int]]:
    return active_items(connection, user_id, int(time())), _discounts(connection)


@transaction(write=True)
def create_order(
    connection, user_id: int, item_key: str, expected_amount: int | None = None,
) -> str | None:
    now = int(time())
    if item_key in active_items(connection, user_id, now):
        return None
    discount = connection.execute(
        "SELECT percent FROM shop_discounts WHERE item = ?", (item_key,)
    ).fetchone()
    amount = SHOP_ITEMS[item_key].price_with_discount(discount[0] if discount else 0)
    if expected_amount is not None and expected_amount != amount:
        raise ShopPriceChanged
    draft = connection.execute(
        """
        SELECT payload FROM star_orders
        WHERE user_id = ? AND item = ? AND amount = ?
          AND checkout_id IS NULL AND refunded = 0
        LIMIT 1
        """,
        (user_id, item_key, amount),
    ).fetchone()
    if draft:
        return draft["payload"]
    payload = "stars_" + token_hex(16)
    connection.execute(
        """
        INSERT INTO star_orders (payload, user_id, item, amount)
        VALUES (?, ?, ?, ?)
        """,
        (payload, user_id, item_key, amount),
    )
    return payload


def matching_order(connection, payload, user_id, currency, amount):
    if currency != "XTR":
        return None
    return connection.execute(
        """
        SELECT * FROM star_orders
        WHERE payload = ? AND user_id = ? AND amount = ?
        """,
        (payload, user_id, amount),
    ).fetchone()


@transaction(write=True, timeout=3)
def approve_checkout(connection, payload, user_id, currency, amount, query_id):
    order = matching_order(connection, payload, user_id, currency, amount)
    if order is None or order["charge_id"] or order["refunded"]:
        return False
    # A Telegram invoice keeps its issued price even after the shop changes.
    if order["item"] not in SHOP_ITEMS:
        return False
    if order["checkout_id"]:
        return order["checkout_id"] == query_id
    now = int(time())
    if order["item"] in active_items(connection, user_id, now):
        return False
    pending = connection.execute(
        """
        SELECT 1 FROM star_orders
        WHERE user_id = ? AND item = ? AND checkout_at > ?
          AND charge_id IS NULL AND refunded = 0
        LIMIT 1
        """,
        (user_id, order["item"], now - CHECKOUT_WINDOW),
    ).fetchone()
    if pending:
        return False
    connection.execute(
        "UPDATE star_orders SET checkout_id = ?, checkout_at = ? "
        "WHERE payload = ?",
        (query_id, now, payload),
    )
    return True


@transaction(write=True)
def settle_order(connection, payload, user_id, currency, amount, charge_id):
    order = matching_order(connection, payload, user_id, currency, amount)
    if order is None or not order["checkout_id"] or order["refunded"]:
        return None
    if order["charge_id"] == charge_id:
        return order["item"]
    if order["charge_id"] or connection.execute(
        "SELECT 1 FROM star_orders WHERE charge_id = ?", (charge_id,)
    ).fetchone():
        return None

    # A delayed receipt is still valid. Extend the term if a second order
    # was already paid after the checkout reservation expired.
    now = int(time())
    previous_end = active_items(connection, user_id, now).get(
        order["item"], now
    )
    connection.execute(
        "UPDATE star_orders SET charge_id = ?, active_until = ? "
        "WHERE payload = ?",
        (charge_id, previous_end + ITEM_DURATION, payload),
    )
    return order["item"]


@transaction(write=True)
def record_refund(connection, payload, charge_id, currency, amount):
    connection.execute(
        """
        UPDATE star_orders SET refunded = 1
        WHERE payload = ? AND amount = ?
          AND (charge_id = ? OR charge_id IS NULL) AND ? = 'XTR'
        """,
        (payload, amount, charge_id, currency),
    )
