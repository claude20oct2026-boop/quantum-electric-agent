#!/usr/bin/env python3
"""
Find customers by first and last name and list each one's most recent orders as JSON.

Usage:
    python tools/find_orders_by_name.py "David Katz"
    python tools/find_orders_by_name.py "Katz, David" --limit 3

Matching ignores case, extra spaces, hyphens, apostrophes and word order, so
"Lior Ben-David", "lior ben david" and "Ben-David, Lior" find the same person.
There is no fuzzy matching: a misspelled name finds nothing.

Output:
    {"ok": true, "found": true, "match_count": N, "ambiguous": N > 1, "customers": [...]}
    {"ok": true, "found": false, "message": ...}
    {"ok": false, "error": ..., "message": ...}    invalid input (exit 2) or database problem (exit 3)

Names are not unique. When several customers match, don't guess which one wrote: ask for
the order number or the email address used for the order.
"""

from store_db import MAX_CUSTOMERS, add_limit_argument, customers_result, make_parser, normalize_name, run


def prepare(args):
    return normalize_name(args.name)


def lookup(conn, name, args):
    display_name, key = name
    customers = conn.execute(
        """
        SELECT customer_id, first_name, last_name, email, city, created_at
        FROM customers
        WHERE replace(replace(replace(lower(first_name || last_name), '-', ''), '''', ''), ' ', '') = :key
           OR replace(replace(replace(lower(last_name || first_name), '-', ''), '''', ''), ' ', '') = :key
        ORDER BY customer_id
        LIMIT :max_rows
        """,
        {"key": key, "max_rows": MAX_CUSTOMERS + 1},
    ).fetchall()
    return customers_result(conn, customers, {"name": display_name}, args.limit, "No customer with this name.")


if __name__ == "__main__":
    parser = make_parser("Find customers' orders by first and last name.")
    parser.add_argument("name", help='First and last name, e.g. "David Katz".')
    add_limit_argument(parser)
    run(parser, prepare, lookup)
