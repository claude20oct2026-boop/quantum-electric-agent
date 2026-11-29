# Example customer emails and ideal replies

Twenty past emails from Quantum Electric customers, each with the reply we'd want to send. They show **how we write**: tone, length, structure, and how policy turns into plain words for the customer.

Keep these rules in mind when using them:

- **Examples don't override policy.** If an example and a policy in [`policies/`](../../policies/) ever disagree, the policy wins.
- **The facts here are made up.** These customers and order numbers aren't in `data/store.sqlite`. Never copy names, dates, amounts or tracking numbers from an example into a real reply. Always look up the real order.
- **They aren't training data.** They're reference material, read when writing a reply.
- **Actions in the replies are done by a person.** When a reply says "I've asked our team to cancel it" or "we've opened an investigation", the person who approves the draft carries out that step.

## How we write

- **Greet the customer by first name** and answer their question in the first lines.
- **Be specific.** Use the order number, product name, dates and amounts from the lookup, not vague wording.
- **Apologise once, and mean it**, when we got something wrong or the customer is having a bad time. Don't over-apologise, and don't blame the courier or the customer.
- **When there are choices, number them**, and say what the customer should do next and by when.
- **Promise only what the policy allows.** Use dates the system or courier gave us; never invent one.
- **Protect privacy.** Discuss an order only with a verified customer, and don't reveal whether an order or account exists to anyone else.
- **Keep it short.** Most replies are 80 to 150 words. Emails are plain text, so no tables.
- **Sign off** as "Quantum Electric Customer Care".

## The examples

| # | Scenario | Policy |
|---|---|---|
| [01](01-where-is-my-order.md) | Where is my order? (in transit) | shipping: Tracking |
| [02](02-waiting-for-bank-transfer.md) | When will it ship? (bank transfer not received) | shipping: Payment |
| [03](03-late-delivery.md) | Angry customer, late delivery | shipping: Late deliveries |
| [04](04-lost-parcel.md) | Courier confirms the parcel is lost | shipping: Late deliveries |
| [05](05-change-address-before-shipping.md) | Change address before shipping | shipping: Changing an order |
| [06](06-change-address-after-shipping.md) | Change address after shipping | shipping: Changing an order |
| [07](07-cancel-before-shipping.md) | Cancel before shipping | refunds: Cancelling an order |
| [08](08-cancel-after-shipping.md) | Cancel after shipping | refunds: Cancelling an order |
| [09](09-return-within-14-days.md) | Change-of-mind return within 14 days | refunds: Returning a product |
| [10](10-return-after-14-days.md) | Return request after 14 days | refunds: After the 14 days |
| [11](11-refund-status.md) | Where is my refund? | refunds: When and how the refund is paid |
| [12](12-partial-return-refund-amount.md) | Why was my refund less than the price? | refunds: How much is refunded |
| [13](13-arrived-damaged.md) | Arrived damaged | warranty: Arrived damaged |
| [14](14-wrong-item.md) | Wrong color sent | warranty: Wrong item sent |
| [15](15-faulty-within-14-days.md) | Faulty in the first 14 days | warranty: Faults in the first 14 days |
| [16](16-warranty-repair.md) | Fault after 14 days, under warranty | warranty: Faults after 14 days |
| [17](17-not-covered-by-warranty.md) | Dropped phone, not covered | warranty: Not covered |
| [18](18-store-pickup.md) | Someone else collecting a pickup order | shipping: Store pickup |
| [19](19-missing-information.md) | No order number, unknown sender | shipping: Verifying the customer |
| [20](20-someone-elses-order.md) | Asking about a family member's order | shipping: Verifying the customer |
