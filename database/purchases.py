"""Хранение счетов и выдача оплаченных усилений."""

from secrets import token_hex
from time import time

from bot.items import ITEM_DURATION, SHOP_ITEMS
from database.base import transaction

CHECKOUT_WINDOW = 600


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


@transaction(write=True)
def create_order(connection, user_id: int, item_key: str) -> str | None:
    now = int(time())
    if item_key in active_items(connection, user_id, now):
        return None
    amount = SHOP_ITEMS[item_key].price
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
    item = SHOP_ITEMS.get(order["item"])
    if item is None or item.price != amount:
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
