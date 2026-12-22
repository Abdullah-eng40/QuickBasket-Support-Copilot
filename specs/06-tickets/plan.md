# Plan: Tickets, handover, and staff desk

## Files
- `copilot/tickets.py`: SQLite ticket desk, deduplication, handover detection, triage integration, approval/rejection.
- `copilot/store.py`: optional `db_path` persistence for refunds and Phase 1 tickets.
- `copilot/cli.py`: staff ticket commands.
- `copilot/api.py` and `copilot/customer_agent.py`: ticket creation and customer-visible references.
- Tests for persistence, transitions, triage, dedupe, refunds, privacy and commands.

## Implementation order
1. Write isolated tests for ticket shape/status rules, restart persistence and handover phrase order.
2. Add SQLite schema/repository behavior and `Store(..., db_path=...)` persistence while preserving in-memory behavior.
3. Implement ticket creation, triage fallback, priority ceiling and duplicate reuse.
4. Implement customer refund routing and approval/rejection with all store rules rechecked.
5. Wire customer listing/API responses and safe event logs.
6. Implement staff CLI list/detail/reply/status/approve/reject commands; verify end-to-end with temporary SQLite.

## Data and safety
- Persist only masked chat summaries and internal notes that are safe for staff use.
- Never charge or pay externally. `issue_refund` is the sole rule-enforcing path.
- Keep local database files out of Git.
