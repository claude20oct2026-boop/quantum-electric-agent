"""
Shared code for the order lookup tools in this folder.

- Opens data/store.sqlite read-only, so a tool can never change the database.
- Normalises what a customer typed (order numbers, emails, names) before searching.
- Builds the JSON the tools print, keeping only the fields customer service needs
  (no street addresses or phone numbers).

Every tool prints exactly one JSON object to stdout and exits with:
    0  the lookup ran, whether or not anything was found ("found": true/false)
    2  the input was invalid, e.g. "abc" as an order number ("ok": false)
    3  the database could not be opened or read ("ok": false)
"""

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
from email.utils import parseaddr
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "store.sqlite"

STATUS_DESCRIPTIONS = {
    "pending_payment": "Waiting for the bank transfer; nothing has shipped yet.",
    "processing": "Paid and being prepared; not shipped yet.",
    "shipped": "With the courier.",
    "ready_for_pickup": "Waiting at the pickup branch.",
    "delivered": "Delivered to the customer (or collected, for store pickup).",
    "cancelled": "Cancelled before shipping and refunded in full.",
    "returned": "Returned after delivery and refunded.",
}


# --------------------------------------------------------------------------- errors and arguments


class ToolError(Exception):
    """A problem to report as {"ok": false, ...} instead of a traceback."""

    def __init__(self, error, message, exit_code=2):
        super().__init__(message)
        self.error = error
        self.message = message
        self.exit_code = exit_code


class JsonArgumentParser(argparse.ArgumentParser):
    """argparse, except that usage errors are reported as JSON like every other result."""

    def error(self, message):
        raise ToolError("invalid_input", message)


def make_parser(description):
    parser = JsonArgumentParser(description=description)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB,
                        help="Path to the SQLite database (default: data/store.sqlite).")
    parser.add_argument("--compact", action="store_true", help="Print the JSON on one line.")
    return parser


def add_limit_argument(parser):
    def positive_int(text):
        if not text.isdigit() or not 1 <= int(text) <= 100:
            raise argparse.ArgumentTypeError("--limit must be a whole number from 1 to 100")
        return int(text)

    parser.add_argument("--limit", type=positive_int, default=10,
                        help="Most recent orders to list per customer (default: 10).")


# --------------------------------------------------------------------------- normalising input

ORDER_ID_RE = re.compile(r"^(?:order\s*)?(?:no\.?\s*|number\s*)?#?\s*(\d{1,9})$", re.IGNORECASE)
EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[a-z]{2,}$")


def normalize_order_id(text):
    """'114712', '#114712', 'order 114712' -> 114712."""
    cleaned = text.strip()
    if not cleaned:
        raise ToolError("invalid_input", "No order number given.")
    match = ORDER_ID_RE.match(cleaned)
    if not match:
        raise ToolError("invalid_input",
                        f"'{cleaned}' is not an order number. Order numbers are digits, e.g. 114712 or #114712.")
    return int(match.group(1))


def normalize_email(text):
    """' Noa.Levi@Example.com ', 'Noa Levi <noa.levi@example.com>' -> 'noa.levi@example.com'."""
    cleaned = text.strip()
    if not cleaned:
        raise ToolError("invalid_input", "No email address given.")
    if cleaned.lower().startswith("mailto:"):
        cleaned = cleaned[len("mailto:"):]
    address = parseaddr(cleaned)[1].strip().lower()
    if not EMAIL_RE.match(address):
        raise ToolError("invalid_input", f"'{text.strip()}' is not a valid email address.")
    return address


def normalize_phone(text):
    """
    Israeli numbers in any common format -> E.164, the form stored in the database:
    '052-222-3344', '0522223344', '+972 52-222-3344', '00972522223344' -> '+972522223344'.
    """
    cleaned = text.strip()
    if not cleaned:
        raise ToolError("invalid_input", "No phone number given.")
    if not re.fullmatch(r"[\d\s\-().+]+", cleaned):
        raise ToolError("invalid_input", f"'{cleaned}' is not a phone number.")
    digits = re.sub(r"\D", "", cleaned)
    international = cleaned.startswith("+") or digits.startswith("00")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("972"):
        national = digits[3:]
    elif international:
        national = None  # another country's number
    elif digits.startswith("0"):
        national = digits[1:]
    else:
        national = digits  # leading 0 left out, e.g. '522223344'
    if national is not None:
        national = national.lstrip("0")
        if len(national) not in (8, 9):
            raise ToolError("invalid_input",
                            f"'{cleaned}' is not a valid Israeli phone number, e.g. 052-222-3344.")
        return "+972" + national
    if not 8 <= len(digits) <= 15:
        raise ToolError("invalid_input", f"'{cleaned}' is not a valid phone number.")
    return "+" + digits


def normalize_name(text):
    """
    Return (display name, match key). The key ignores case, spaces, hyphens and apostrophes,
    so 'Lior Ben-David', 'lior ben david' and 'Lior BenDavid' all give 'liorbendavid'.
    """
    cleaned = text.strip()
    if not cleaned:
        raise ToolError("invalid_input", "No name given.")
    if any(ch.isdigit() or ch == "@" for ch in cleaned):
        raise ToolError("invalid_input",
                        f"'{cleaned}' doesn't look like a name. To search by email or order number, "
                        "use find_orders_by_email.py or find_order_by_id.py.")
    words = re.sub(r"[,\-‐-―_]", " ", cleaned).split()
    if len(words) < 2:
        raise ToolError("invalid_input",
                        f"Give a first and a last name, e.g. \"David Katz\". '{cleaned}' alone matches too many customers.")
    key = "".join(re.sub(r"[^\w]", "", word.lower()) for word in words)
    return " ".join(words), key


# --------------------------------------------------------------------------- database


def connect(db_path):
    """Open the database read-only. Any attempt to write raises sqlite3.OperationalError."""
    path = Path(db_path)
    if not path.is_file():
        raise ToolError("database_not_found", f"Database file not found: {path}", 3)
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def _money(value):
    return None if value is None else round(value, 2)


def _days_since(timestamp, today):
    return None if not timestamp else (today - dt.date.fromisoformat(timestamp[:10])).days


def get_order(conn, order_id, today=None):
    """Full details of one order, or None if there is no such order."""
    order = conn.execute(
        """
        SELECT o.*, c.first_name, c.last_name, c.email
        FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        WHERE o.order_id = ?
        """,
        (order_id,),
    ).fetchone()
    if order is None:
        return None
    items = conn.execute(
        """
        SELECT p.sku, p.name, i.quantity, i.unit_price, i.line_total, i.returned_quantity
        FROM order_items i
        JOIN products p ON p.product_id = i.product_id
        WHERE i.order_id = ?
        ORDER BY i.order_item_id
        """,
        (order_id,),
    ).fetchall()

    today = today or dt.date.today()
    estimated = order["estimated_delivery"]
    return {
        "order_id": order["order_id"],
        "order_date": order["order_date"],
        "status": order["status"],
        "status_description": STATUS_DESCRIPTIONS.get(order["status"], ""),
        "cancelled_at": order["cancelled_at"],
        "customer": {
            "customer_id": order["customer_id"],
            "first_name": order["first_name"],
            "last_name": order["last_name"],
            "email": order["email"],
        },
        "items": [
            {
                "sku": item["sku"],
                "name": item["name"],
                "quantity": item["quantity"],
                "unit_price": _money(item["unit_price"]),
                "line_total": _money(item["line_total"]),
                "returned_quantity": item["returned_quantity"],
            }
            for item in items
        ],
        "payment": {
            "currency": "ILS",
            "method": order["payment_method"],
            "status": order["payment_status"],
            "subtotal": _money(order["subtotal"]),
            "discount_code": order["discount_code"],
            "discount_amount": _money(order["discount_amount"]),
            "shipping_cost": _money(order["shipping_cost"]),
            "total": _money(order["total"]),
            "refunded_amount": _money(order["refunded_amount"]),
            "refunded_at": order["refunded_at"],
        },
        "delivery": {
            "method": order["shipping_method"],
            "ship_to_city": order["shipping_city"],
            "pickup_branch": order["pickup_branch"],
            "carrier": order["carrier"],
            "tracking_number": order["tracking_number"],
            "estimated_delivery": estimated,
            "shipped_at": order["shipped_at"],
            "delivered_at": order["delivered_at"],
        },
        "days_since_order": _days_since(order["order_date"], today),
        "days_since_delivery": _days_since(order["delivered_at"], today),
        "delivery_overdue": bool(order["status"] == "shipped" and estimated and today > dt.date.fromisoformat(estimated)),
    }


def customer_with_orders(conn, customer, limit):
    """A customer's identifying fields plus a short summary of their most recent orders."""
    total_orders = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE customer_id = ?", (customer["customer_id"],)
    ).fetchone()[0]
    orders = conn.execute(
        """
        SELECT order_id, order_date, status, total
        FROM orders
        WHERE customer_id = ?
        ORDER BY order_date DESC
        LIMIT ?
        """,
        (customer["customer_id"], limit),
    ).fetchall()

    items_by_order = {o["order_id"]: [] for o in orders}
    if orders:
        placeholders = ", ".join("?" * len(orders))
        rows = conn.execute(
            f"""
            SELECT i.order_id, p.name, i.quantity
            FROM order_items i
            JOIN products p ON p.product_id = i.product_id
            WHERE i.order_id IN ({placeholders})
            ORDER BY i.order_item_id
            """,
            [o["order_id"] for o in orders],
        ).fetchall()
        for row in rows:
            label = row["name"] if row["quantity"] == 1 else f"{row['name']} x{row['quantity']}"
            items_by_order[row["order_id"]].append(label)

    return {
        "customer_id": customer["customer_id"],
        "first_name": customer["first_name"],
        "last_name": customer["last_name"],
        "email": customer["email"],
        "city": customer["city"],
        "customer_since": customer["created_at"][:10],
        "total_orders": total_orders,
        "orders_shown": len(orders),
        "orders": [
            {
                "order_id": o["order_id"],
                "order_date": o["order_date"],
                "status": o["status"],
                "total": _money(o["total"]),
                "items": items_by_order[o["order_id"]],
            }
            for o in orders
        ],
    }


MAX_CUSTOMERS = 20


def customers_result(conn, customers, query, limit, not_found_message):
    """Result for lookups that can match several customers (by name, by phone)."""
    if not customers:
        return {"ok": True, "found": False, "query": query, "message": not_found_message}
    shown = customers[:MAX_CUSTOMERS]
    result = {
        "ok": True,
        "found": True,
        "query": query,
        "match_count": len(shown),
        "ambiguous": len(customers) > 1,
        "customers": [customer_with_orders(conn, c, limit) for c in shown],
    }
    if len(customers) > MAX_CUSTOMERS:
        result["truncated"] = True
        result["message"] = f"More than {MAX_CUSTOMERS} customers match; only the first {MAX_CUSTOMERS} are shown."
    return result


# --------------------------------------------------------------------------- running a tool


def emit(result, compact):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    print(json.dumps(result, ensure_ascii=False, indent=None if compact else 2))


def run(parser, prepare, lookup):
    """
    Parse arguments, normalise the input with prepare(args), then run lookup(conn, value, args)
    against the read-only database. Print the result (or the error) as JSON and exit.
    """
    compact = "--compact" in sys.argv[1:]
    try:
        args = parser.parse_args()
        value = prepare(args)
        conn = connect(args.db)
        try:
            result = lookup(conn, value, args)
        finally:
            conn.close()
        exit_code = 0
    except ToolError as err:
        result, exit_code = {"ok": False, "error": err.error, "message": err.message}, err.exit_code
    except sqlite3.Error as err:
        result, exit_code = {"ok": False, "error": "database_error", "message": str(err)}, 3
    emit(result, compact)
    sys.exit(exit_code)
