# Tasks: Customer agent and backend

- [x] **1. Tests: login, context, privacy, API contract** (A1 to A4, A7, A8, A10). Done when: tests cover indistinguishable login failures, session-derived identity, exact tool names, ownership privacy, routes and authentication.
- [x] **2. Customer loading and authentication primitives** (A1, A2). Done when: customer loading and last-four check pass without revealing which login value was wrong.
- [x] **3. Customer tools** (A3, A4, A7). Done when: all eight tools use authenticated runtime context and foreign/missing orders have the same result.
- [x] **4. Assistant instructions and chat context** (A5, A6, A11). Done when: help citations, no-guess behavior, language/scope, isolated memory and failure fallback pass with a fake model.
- [x] **5. FastAPI auth and endpoints** (A2, A8, A9, A10). Done when: login/logout/health/chat/ticket routes match the request/response contract and token checks.
- [x] **6. CORS, logging, and regression checks** (A10 to A12). Done when: origin policy, privacy-safe logs and Phase 1 tests pass offline.
