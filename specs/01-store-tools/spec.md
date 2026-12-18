# Spec: Store tools and privacy

Status: Draft (set to Checked after your own review)
Rules: R1 to R18. Plain Python, no AI. Today is 2026-12-21.

## Goal
Staff and the copilot get correct, private order data, and refunds that always follow the rules.

## Acceptance criteria
The fixtures in `data/orders.json` and `data/products.json` contain made-up values for these criteria.

| ID | Given | When | Then |
|---|---|---|---|
| R1a | the inputs `qb1001`, `QB 1001`, `#qb-1001` | each is normalised | each gives `QB-1001` |
| R1b | `QB-101`, `QB-10011`, `1001`, `hello` | normalised | none is an order ID |
| R2a | order QB-1001 | `get_order("qb1001")` | all R2 fields, status delivered, total 3,020 |
| R2b | order ID `QB-9999`, which is not in the fixtures | looked up | nothing |
| R3 | order QB-1001 | looked up | phone is `0300-*****67`, full number nowhere |
| R4 | QB-1018, whose note has a phone number | looked up | note shows `[PHONE]`, not the number |
| R5a | `Call 0300-1234567` | masked | `Call [PHONE]` |
| R5b | `03001234567`, `+92 300 1234567`, `+923001234567` | masked | each is `[PHONE]` |
| R5c | `12345-1234567-1`, `name@example.com`, `4111 1111 1111 1111` | masked | `[CNIC]`, `[EMAIL]`, `[CARD]` |
| R5d | `QB-1001 costs 3,020` | masked | unchanged |
| R6a | part of the name `almond` or SKU `M-202`, in any case | searched | Almond Milk matches with price and stock |
| R6b | term `a`, which matches more than 5 fixture products | searched | exactly 5 |
| R6c | an empty string | searched | nothing |
| R7 | order `QB-1006` with status `processing` | refund checked | refused |
| R8a | QB-1003, a SKU not in it | checked | refused |
| R8b | QB-1003, `e-401`, damaged | checked | eligible |
| R9a | QB-1003, E-401, `Damaged` | checked | eligible |
| R9b | `wrong item`, `wrong-item` on QB-1003, E-401 | checked | both accepted |
| R9c | reason `too_expensive` | checked | refused |
| R10a | E-401 (electronics), `expired` | checked | refused |
| R10b | E-401, `not_working`, `changed_mind` | checked | `not_working` yes, `changed_mind` no |
| R10c | `QB-1001`/`F-104` (fresh), `QB-1002`/`G-201` (grocery), `QB-1008`/`H-301` (household), and `QB-1003`/`E-401` (electronics) | each reason is checked on each category | damaged/wrong_item/missing are allowed for all four; expired for fresh and grocery only; not_working for electronics only; changed_mind for grocery and household only; all other category/reason combinations are refused |
| R11a | QB-1003, E-401, damaged (day 7) | checked | eligible, 6,500 |
| R11b | QB-1004, H-301, damaged (day 8) | checked | refused |
| R11c | fresh item `F-104` in `QB-1001`, delivered yesterday (2026-12-20) | checked | eligible (day 1) |
| R11d | QB-1002, F-104, damaged (day 2) | checked | refused |
| R11e | non-fresh item `H-301` in `QB-1008`, delivered 6 days ago (2026-12-15) | checked | eligible |
| R12 | `F-104` in `QB-1001` (quantity 2, price 500 each; delivery fee 120) | checked | amount is 1,000, with no delivery fee included |
| R13 | QB-1003 E-401 already refunded | issued again | refused, one refund stays |
| R14a | QB-1004 H-301 (too late) | `issue_refund` called directly | refused, nothing recorded |
| R14b | one refused attempt first | a valid refund is issued | it is `RF-0001`; the next is `RF-0002` |
| R15a | summaries of 0, 1, 200, 201 characters | ticket created | 1 and 200 accepted; others refused |
| R15b | an unknown order ID | ticket created | refused, no ticket, no number used |
| R15c | no order ID | ticket created | accepted |
| R16 | a category or priority outside the lists | ticket created | refused, no ticket |
| R17 | two valid tickets | created | `T-0001`, `T-0002` |
| R18 | two stores, one with a ticket and a refund | the other is read | empty |

## Edge cases
- A refused refund changes nothing: no record, no number.
- Two lines of one order are refunded separately (R13 is per line).
- An order ID inside other text is not by itself an order ID.
- A delivered date later than today: ask the client, the brief does not say.

## Not included
Real payments, saving data after the program closes, any AI.
