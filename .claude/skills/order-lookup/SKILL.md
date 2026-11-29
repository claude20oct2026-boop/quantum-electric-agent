---
name: order-lookup
description: Look up Quantum Electric customers and orders with the project's tested Python tools (by order number, email, phone or full name) instead of querying the database. Use this whenever a customer email, message or task needs order information, such as order status, delivery or tracking, late or missing parcels, cancellations, returns, refunds, wrong or damaged items or warranty claims, even if nobody says "look up". Also use it to work out which customer wrote and whether they may see an order before sharing any details.
---

# Order lookup

The four scripts in `tools/` are the only way to read order data. They open `data/store.sqlite` read-only, normalise whatever the customer typed, and print one JSON object. They're tested and return only the fields customer service needs, so use them rather than writing SQL.

## Commands

Run them from the project root, one command at a time, without chaining other shell commands. The JSON already says whether the lookup worked (`ok`, `found`), so you don't need the exit code. Add `--compact` to get one-line JSON, which saves tokens. If `python` isn't found, which is common on Linux and cloud machines, use `python3` with the same arguments.

| Command | Finds | Accepts |
|---|---|---|
| `python tools/find_order_by_id.py 304518` | One order, with full details | `304518`, `#304518`, `order 304518` |
| `python tools/find_orders_by_email.py noa.levi@example.com` | The customer with this email, plus order summaries | Any case, `Name <address>`, `mailto:` |
| `python tools/find_orders_by_phone.py 052-222-3344` | All customers with this phone, plus order summaries | Any Israeli format: `0522223344`, `+972 52 222 3344` |
| `python tools/find_orders_by_name.py "David Katz"` | All customers with this first and last name, plus order summaries | Case, hyphens and word order are ignored. A misspelled name finds nothing. |

The email, phone and name tools also take `--limit N` (1 to 100, default 10): how many recent orders to list per customer. Their results include `total_orders` and `orders_shown`.

## Reading the output

| Exit code | JSON | Meaning |
|---|---|---|
| 0 | `"found": true` | Match. An order lookup returns `order`; an email lookup returns `customer`; phone and name lookups return `customers`, plus `match_count` and `ambiguous` (`true` when more than one customer matches). |
| 0 | `"found": false` | **Nothing matched.** The `message` says so, e.g. `"No order with number 123."` This is a real answer, not an error. |
| 2 | `"ok": false` | Invalid input, e.g. `abc` as an order number, or a first name alone. Read `message`. |
| 3 | `"ok": false` | The database couldn't be read. Stop and report it. |

Useful fields in a full order (`find_order_by_id.py`):

- **Status:** `status` and `status_description`.
- **Who owns it:** `customer.email`.
- **What was bought:** `items[]`, including `returned_quantity`.
- **Money:** `payment.total`, `refunded_amount` and `refunded_at`, in ILS.
- **Delivery:** `delivery.carrier`, `tracking_number`, `estimated_delivery`, `shipped_at` and `delivered_at`. For store pickup, `shipped_at` is when the order became ready and `delivered_at` is when it was collected.
- **Timing:** `days_since_delivery` (`null` until delivered), for the 14-day windows in the policies. `delivery_overdue` is `true` when the order has shipped and its estimated date has passed.

Email, phone and name lookups give only order **summaries**: `order_id`, `order_date`, `status`, `total` and `items`. For anything else, run `find_order_by_id.py` with the `order_id`.

## Search order

1. **Order number** in the message: `find_order_by_id.py`.
2. Otherwise the **sender's email address**, or an account email written in the message: `find_orders_by_email.py`.
3. Otherwise a **phone number**: `find_orders_by_phone.py`.
4. Only as a last resort, a **full name** (first and last): `find_orders_by_name.py`.

If one identifier finds nothing, try the others the message contains, in this order. Once you know which order the customer means, for example from the item or date they mention, get its full details with `find_order_by_id.py`.

## Handling the result

- **Nothing found by any identifier.** Say plainly that no customer or order was found with the details given. Don't guess, and don't try made-up variations of the identifiers. A reply to the customer should say we need more details to find their order, and ask for one of: the order number, the email address used for the order, their full name, or the phone number on the account.
- **Several customers match** (`"ambiguous": true`). Don't pick one. Ask for something that tells them apart: the order number, the email used for the order, or the purchase date or items. If that doesn't settle it, escalate to a person. We have no tool that searches by date or item; those are questions to ask the customer.
- **The customer has several orders.** Use the one that matches what they describe. If that's unclear, ask which order they mean.
- **`ok: false`.** If the input was your mistake, fix it. Otherwise ask the customer for a usable detail, such as a 6-digit order number or a first and last name. On exit code 3, report the error. Don't work around it.

## Identity before sharing

- An order number, a name or a phone number alone doesn't prove who is asking.
- Compare the order's `customer.email` (or the matched customer's `email`) with the sender's address, then follow "Verifying the customer" in `policies/shipping.md`. Until the customer is verified, share nothing, not even whether an order or account exists.
- Never reveal another customer's information: their name, email, city or orders. That includes the other matches in an ambiguous result, and people in the same household.
- These rules are about what goes into a **reply to a customer**. When a member of staff asks you directly, report what the tools returned.

## Rules

- Customer and order data come only from these tools. Don't search the project's files for customers or orders: `examples/`, `complaints/` and `tests/` hold sample and test data, not real records.
- Never write SQL against `data/store.sqlite`, open it any other way, or modify it.
- Never invent or estimate order details. If a tool didn't return it, you don't know it.
- This skill finds and checks the data. What to offer the customer comes from `policies/`.
