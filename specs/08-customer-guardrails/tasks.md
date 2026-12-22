# Tasks: Customer guardrails and evaluations

- [ ] **1. Tests: customer limits and injected data** (G13 to G17). Done when: offline tests prove data/instruction separation, isolation, lockout, rate limit and refund-call limit.
- [ ] **2. Customer guardrail wiring** (G1-G7, G9, G13, G14, G17). Done when: Phase 1 safety behavior applies to customer chat with the Phase 2 refund policy.
- [ ] **3. Backend abuse limits and secret checks** (G15, G16, G18). Done when: per-customer message limits, wrong-login lockout and credential boundaries pass tests.
- [ ] **4. Evals and fixture validation** (E1-E4). Done when: input formats/expected fixture ownership are validated and eval runner writes scores, short replies and separate JSONL logs.
- [ ] **5. Run Phase 2 evals** (E1-E3). Done when: thresholds are met, failures are investigated without weakening guardrails, and results are recorded. Run only after order/customer fixtures are authoritative.
