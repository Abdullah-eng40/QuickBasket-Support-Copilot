# Plan: Store tools and privacy

## Files
- `copilot/safety.py`: `mask_pii`
- `copilot/store.py`: `normalize_order_id`, `Store`
- `tests/test_store.py`

## Functions
| Function | Rules |
|---|---|
| `mask_pii` | R5 |
| `normalize_order_id` | R1 |
| `Store.get_order` | R2, R3, R4 |
| `Store.find_products` | R6 |
| `Store.check_refund` | R7 to R13 |
| `Store.issue_refund` | R14, R13 |
| `Store.create_ticket` | R15 to R17 |
| `Store.__init__` | R18 |

## Design
- Each `Store` loads `data/` and holds its own ticket list, refund list and set of refunded lines.
- `issue_refund` calls `check_refund`, so the rules exist once.
- A number is taken only after every check passes.
- Days are `store_today()` minus the delivery date.
- Mask in this order: email, card, CNIC, phone, so a shorter pattern cannot eat part of a longer value.
- Reasons are lowercased, with spaces and dashes turned into `_`.

## Test plan
One test per criterion in the spec, named by its ID (37 tests, above the minimum of 18).

## Risks
Return shapes are fixed by the official TECH-REQUIREMENTS section 4. Confirm them before writing tests.
