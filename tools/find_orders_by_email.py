#!/usr/bin/env python3
"""
Find a customer by email address and list their most recent orders as JSON.

Usage:
    python tools/find_orders_by_email.py noa.levi@example.com
    python tools/find_orders_by_email.py "Noa Levi <Noa.Levi@Example.com>" --limit 5

Output:
    {"ok": true, "found": true, "customer": {..., "orders": [...]}}   customer and order summaries
    {"ok": true, "found": false, "message": ...}                      no customer with that email
    {"ok": false, "error": ..., "message": ...}                       invalid input (exit 2) or database problem (exit 3)

The order summaries are short. For an order's items, payment and tracking, run
find_order_by_id.py with its order_id.
"""

from store_db import add_limit_argument, customer_with_orders, make_parser, normalize_email, run


def prepare(args):
    return normalize_email(args.email)


def lookup(conn, email, args):
    customer = conn.execute(
        """
        SELECT customer_id, first_name, last_name, email, city, created_at
        FROM customers
        WHERE email = ?
        """,
        (email,),
    ).fetchone()
    if customer is None:
        return {"ok": True, "found": False, "query": {"email": email},
                "message": "No customer with this email address."}
    return {"ok": True, "found": True, "query": {"email": email},
            "customer": customer_with_orders(conn, customer, args.limit)}


if __name__ == "__main__":
    parser = make_parser("Find a customer's orders by email address.")
    parser.add_argument("email", help="Email address, e.g. noa.levi@example.com.")
    add_limit_argument(parser)
    run(parser, prepare, lookup)
