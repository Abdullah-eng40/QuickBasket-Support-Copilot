# Spec: Tickets, handover, and staff desk

Status: Draft
Rules: T1 to T13; R19 to R23. Feature 6 in the Phase 2 client brief.

## Goal
Persist customer tickets and refunds, route safety/legal/human requests appropriately, and give staff a terminal workflow that rechecks refund rules before payment.

## Acceptance criteria
| ID | Given | When | Then |
|---|---|---|---|
| T1 | a configured SQLite path | store/desk is reopened | tickets and refunds persist; `:memory:` remains available to tests |
| T2 | a valid ticket | ticket is read | all required fields exist; summary is 1–200 chars; masked chat summary is at most 500 chars; refund tickets include SKU and amount |
| T3 | each status | a transition is requested | only the listed transitions succeed; closed is final |
| T4 | handover reason | ticket is created | required default priority is used (normal/high/urgent per reason) |
| T5 | each listed human phrase with case/extra spaces varied | message is checked | `asked_for_human` is detected |
| T6a | any new customer ticket | created | triage sets category, priority, language, order ID, summary, and human need |
| T6b | triage fails | ticket is created | ticket survives with reason-based defaults |
| T6c | triage priority below required reason priority | ticket is created | higher priority is kept |
| T7a | open ticket for same customer and order | duplicate handover occurs | internal note is added and existing ticket number is returned |
| T7b | no order ID and an open ticket for same customer/reason | duplicate handover occurs | existing ticket is reused |
| T8a | refund fails any Phase 1 rule | customer requests refund | refused with reason; nothing paid or ticketed |
| T8b | eligible refund is Rs 1,000 or less | requested | paid once and refund ID/amount returned |
| T8c | eligible refund exceeds Rs 1,000 | requested | no payment; `refund_review` ticket is created |
| T9 | customer handover ticket exists | chat response is built | reply includes ticket ID, status, and `Our team replies within 24 hours.` |
| T10 | customer requests own tickets | listed | only ticket ID/status/summary/order ID/staff reply for that customer; no internal note/other customer |
| T11a | multiple open tickets | staff lists | urgent first, then oldest |
| T11b | staff opens/replies/changes a valid ticket | command runs | full details are shown; reply sets `waiting_on_customer`; statuses obey T3 |
| T11c | refund ticket approved | staff command runs | `store.issue_refund` rechecks all rules; failure pays nothing and exposes reason |
| T11d | refund ticket rejected with reason | staff command runs | reason is saved as staff reply and ticket is resolved |
| T12 | ticket/refund/handover action occurs | logs are written | required `ticket_created`, `ticket_updated`, `escalated`, `refund_paid`, or `refund_ticket` event has safe fields |
| T13 | customer request | status/approval action is attempted | no customer endpoint can change ticket status or approve refund |
| R21/R22 | safety or legal/public-complaint term | text is checked | safety wins first, then legal, then human request |
| R23 | triage receives a chat summary | result is stored | personal data is masked before persistence |

## Dependencies
Requires Phase 1 `Store` refund logic and Feature 5 customer context/API. SQLite path is `DB_PATH`.

## Not included
Staff web interface, real payment processing, production database service.
