# Tasks: Tickets, handover, and staff desk

- [x] **1. Tests: storage and ticket contract** (T1 to T3). Done when: tests cover required fields, SQLite restart persistence, and all valid/invalid status transitions.
- [x] **2. SQLite persistence for store data** (T1, X3, R13). Done when: a new `Store` on the same DB restores refunds and tickets and the Phase 1 in-memory behavior remains.
- [x] **3. Handover detection and ticket desk** (T4, T5, T7). Done when: precedence, phrase matching, reason priority, ticket shape and deduplication pass.
- [ ] **4. Triage and privacy-safe fallback** (T2, T6, R19 to R23). Done when: triage fields/priority are applied, failures preserve defaults, and persisted summaries are masked.
- [ ] **5. Customer refund routing and staff decisions** (T8, T11, T13). Done when: small eligible refunds pay once, larger eligible refunds ticket, and approval reruns all store rules.
- [ ] **6. Customer ticket view and event logging** (T9, T10, T12). Done when: customer response/listing is scoped and required logs contain no secrets/PII.
- [ ] **7. Staff CLI and regression check** (T11). Done when: list/detail/reply/status/approve/reject work and the suite passes.
