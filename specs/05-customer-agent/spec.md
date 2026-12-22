# Spec: Customer agent and backend

Status: Draft
Rules: A1 to A12. Feature 5 in the Phase 2 client brief.

## Goal
Let an authenticated customer ask QuickBasket questions using only their own session context, their own order tools, and cited help-center search results.

## Acceptance criteria
| ID | Given | When | Then |
|---|---|---|---|
| A1 | unknown customer ID or incorrect phone suffix | login is attempted | both return the same 401 detail text |
| A2 | correct customer ID and last four phone digits | login succeeds | an unpredictable session token is returned |
| A3 | authenticated request | tools or agent run | customer ID is taken only from session context, never message/tool arguments |
| A4 | customer agent | tools are inspected | exactly the eight required tools exist: `search_help`, `get_my_orders`, `get_order`, `find_products`, `check_refund`, `request_refund`, `create_ticket`, `check_my_tickets` |
| A5a | help question | assistant replies | answer uses only `search_help` results and cites `From: <title>` |
| A5b | help search says not found | assistant replies | says it cannot find the answer and offers a ticket; it does not guess |
| A5c | order/product question | assistant replies | order facts come from tools; language follows English, Urdu, or Roman Urdu; scope stays QuickBasket |
| A6a | two messages in one customer/chat | second message runs | first message is in that thread's history |
| A6b | another chat or customer with same chat ID | message runs | prior thread/customer history is inaccessible |
| A7 | order ID owned by another customer or nonexistent | `get_order` is called | identical not-found text is returned |
| A8 | API app | routes are inspected | health, login, logout, chat, and own-ticket routes exist as specified |
| A9 | chat produces sources/ticket | response returns | JSON includes chat ID, reply, sources, and ticket number/status or null |
| A10a | request without valid bearer token | protected endpoint is called | 401 |
| A10b | browser request from a disallowed origin | CORS is checked | origin is not allowed; configured frontend origin is allowed |
| A11 | model tool or help center raises | request runs | customer receives an apology and ticket offer; backend remains available |
| A12a | customer request is logged | log entry is written | Phase 1 format plus customer ID is present |
| A12b | login/chat log | sensitive values are inspected | session tokens and API keys are absent; PII is masked |

## Dependencies and data
- Requires Feature 4 help search and Phase 1 store tools/guardrails.
- Customer records come from the supplied `data/customers.json`.
- The supplied customers and current `data/orders.json` conflict in identities/ownership and the provided attacks expect different `QB-1008` contents. No customer-order ownership behavior can be signed off until an authoritative Phase 2 order fixture is supplied or approved.

## Not included
Ticket database/staff desk implementation (Feature 6), website UI (Feature 7), Phase 2 attack/eval completion (Feature 8).
