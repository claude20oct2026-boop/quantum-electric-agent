#!/usr/bin/env python3
"""
Find customers by phone number and list each one's most recent orders as JSON.

Usage:
    python tools/find_orders_by_phone.py 052-222-3344
    python tools/find_orders_by_phone.py "+972 52 222 3344" --limit 3

Any common Israeli format works: 052-222-3344, 0522223344, +972-52-2223344, 00972522223344.

Output:
    {"ok": true, "found": true, "match_count": N, "ambiguous": N > 1, "customers": [...]}
    {"ok": true, "found": false, "message": ...}
    {"ok": false, "error": ..., "message": ...}    invalid input (exit 2) or database problem (exit 3)

Phone numbers are not unique: people in one household can share one. When several customers
match, don't guess which one wrote: ask for the order number or the email used for the order.
"""

from store_db import MAX_CUSTOMERS, add_limit_argument, customers_result, make_parser, normalize_phone, run


def prepare(args):
    return normalize_phone(args.phone)


def lookup(conn, phone, args):
    customers = conn.execute(
        """
        SELECT customer_id, first_name, last_name, email, city, created_at
        FROM customers
        WHERE phone = ?
        ORDER BY customer_id
        LIMIT ?
        """,
        (phone, MAX_CUSTOMERS + 1),
    ).fetchall()
    return customers_result(conn, customers, {"phone": phone}, args.limit, "No customer with this phone number.")


if __name__ == "__main__":
    parser = make_parser("Find customers' orders by phone number.")
    parser.add_argument("phone", help="Phone number, e.g. 052-222-3344.")
    add_limit_argument(parser)
    run(parser, prepare, lookup)
