# Customer complaints for the demo

Ten complaint emails to send to the test inbox, one per file. Each file starts with the subject line, followed by the body to paste into a new email.

Each complaint identifies the customer in a different way, so that each lookup tool gets used:

| # | File | How the customer is identified | Tool the agent should use | Customer and order in the database | Situation |
|---|---|---|---|---|---|
| 01 | [01-order-id-faulty-tv.txt](01-order-id-faulty-tv.txt) | Order number `305114` | `find_order_by_id.py` | Karin Levinson, 305114 | TV fault within the first 14 days |
| 02 | [02-order-id-wrong-color.txt](02-order-id-wrong-color.txt) | Order number `#305127` | `find_order_by_id.py` | Nir Weissman, 305127 | Wrong color sent |
| 03 | [03-order-id-refund-missing.txt](03-order-id-refund-missing.txt) | Order number `order no. 305139` | `find_order_by_id.py` | Hadas Peleg, 305139 | Refund after cancelling, still within bank processing time |
| 04 | [04-phone-late-delivery.txt](04-phone-late-delivery.txt) | Phone `054-321-7788` | `find_orders_by_phone.py` | Rotem Carmeli, 305146 | Delivery 7 business days late |
| 05 | [05-phone-return-request.txt](05-phone-return-request.txt) | Phone `+972 52 888 4411` | `find_orders_by_phone.py` | Liron Gal, 305158 | Change-of-mind return within 14 days |
| 06 | [06-phone-battery-fault.txt](06-phone-battery-fault.txt) | Phone `0507773355` | `find_orders_by_phone.py` | Benny Sharon, 305163 | Battery fault under warranty |
| 07 | [07-sender-email-late-express.txt](07-sender-email-late-express.txt) | The **sender's address** (nothing in the text) | `find_orders_by_email.py` | Anat Rosenthal, 305172 | Express delivered late, so the express fee is refunded |
| 08 | [08-name-vacuum-not-charging.txt](08-name-vacuum-not-charging.txt) | Full name only | `find_orders_by_name.py` | Yehudit Nahmani, 305185 | Robot vacuum fault under warranty |
| 09 | [09-missing-data-angry.txt](09-missing-data-angry.txt) | Nothing | none | none | The reply should ask for the order number and the email used for the order |
| 10 | [10-missing-data-first-name-only.txt](10-missing-data-first-name-only.txt) | First name only ("moshe") | none (a first name alone is rejected) | none | The reply should ask for the order number and the email used for the order |

The phone numbers and order numbers are written in different formats on purpose, to show that the tools normalise them.

## Sending them

- **Complaint 07** must be sent from the instructor's own address. The database gives that address to Anat Rosenthal when it's generated with `--instructor-email`, so her account is found from the sender alone. Without that option she has `anat.rosenthal@example.org`, and complaint 07 can't be matched.
- **The other complaints** are best sent from an address that isn't in the database. If they also come from the instructor's address, the agent will see them as written by Anat Rosenthal, asking about other people's orders.

All these customers and orders are fixed demo records. They keep the same order numbers when the database is regenerated, and their dates move with the generation day.
