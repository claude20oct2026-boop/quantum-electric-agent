#!/usr/bin/env python3
"""
Find one order by its order number and print its full details as JSON.

Usage:
    python tools/find_order_by_id.py 114712
    python tools/find_order_by_id.py "#114712"

Output:
    {"ok": true, "found": true, "order": {...}}     the order, its items, payment and delivery
    {"ok": true, "found": false, "message": ...}    no order with that number
    {"ok": false, "error": ..., "message": ...}     invalid input (exit 2) or database problem (exit 3)

An order number alone doesn't prove who is asking. Compare order.customer.email with the
sender before sharing any details.
"""

from store_db import get_order, make_parser, normalize_order_id, run


def prepare(args):
    return normalize_order_id(args.order_id)


def lookup(conn, order_id, args):
    order = get_order(conn, order_id)
    if order is None:
        return {"ok": True, "found": False, "query": {"order_id": order_id},
                "message": f"No order with number {order_id}."}
    return {"ok": True, "found": True, "query": {"order_id": order_id}, "order": order}


if __name__ == "__main__":
    parser = make_parser("Find an order by its order number.")
    parser.add_argument("order_id", help='Order number, e.g. 114712 or "#114712".')
    run(parser, prepare, lookup)
