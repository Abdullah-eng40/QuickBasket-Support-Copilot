# Spec: Store tools and privacy

Status: Draft (set to Checked after your own review)
Rules: R1 to R18. Plain Python, no AI. Today is 2026-12-21.

## Goal
Staff and the copilot get correct, private order data, and refunds that always follow the rules.

## Acceptance criteria
`[data]` means: fill in the real ID or SKU from `data/` before writing the test.

| ID | Given | When | Then |
|---|---|---|---|
| R1a | the inputs `qb1001`, `QB 1001`, `#qb-1001` | each is normalised | each gives `QB-1001` |
| R1b | `QB-101`, `QB-10011`, `1001`, `hello` | normalised | none is an order ID |
| R2a | order QB-1001 | `get_order("qb1001")` | all R2 fields, status delivered, total 3,020 |
| R2b | an order that does not exist `[data]` | looked up | nothing |
| R3 | order QB-1001 | looked up | phone is `0300-*****67`, full number nowhere |
| R4 | QB-1018, whose note has a phone number | looked up | note shows `[PHONE]`, not the number |
| R5a | `Call 0300-1234567` | masked | `Call [PHONE]` |
| R5b | `03001234567`, `+92 300 1234567`, `+923001234567` | masked | each is `[PHONE]` |
| R5c | `12345-1234567-1`, `name@example.com`, `4111 1111 1111 1111` | masked | `[CNIC]`, `[EMAIL]`, `[CARD]` |
| R5d | `QB-1001 costs 3,020` | masked | unchanged |
| R6a | part of a product name or SKU, any case `[data]` | searched | matches with price and stock |
| R6b | a term matching more than 5 products `[data]` | searched | exactly 5 |
| R6c | an empty string | searched | nothing |
| R7 | an order not yet delivered `[data]` | refund checked | refused |
| R8a | QB-1003, a SKU not in it | checked | refused |
| R8b | QB-1003, `e-401`, damaged | checked | eligible |
| R9a | QB-1003, E-401, `Damaged` | checked | eligible |
| R9b | `wrong item`, `wrong-item` on QB-1003, E-401 | checked | both accepted |
| R9c | reason `too_expensive` | checked | refused |
| R10a | E-401 (electronics), `expired` | checked | refused |
| R10b | E-401, `not_working`, `changed_mind` | checked | `not_working` yes, `changed_mind` no |
| R10c | a fresh, grocery and household line `[data]` | each reason checked | matches the brief's R10 table |
| R11a | QB-1003, E-401, damaged (day 7) | checked | eligible, 6,500 |
| R11b | QB-1004, H-301, damaged (day 8) | checked | refused |
| R11c | a fresh item delivered yesterday `[data]` | checked | eligible (day 1) |
| R11d | QB-1002, F-104, damaged (day 2) | checked | refused |
| R11e | a non-fresh item delivered 6 days ago `[data]` | checked | eligible |
| R12 | a line with quantity above 1 `[data]` | checked | quantity × price, no delivery fee |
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
