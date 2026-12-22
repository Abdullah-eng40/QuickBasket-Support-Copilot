# Plan: Customer agent and backend

## Files
- `copilot/customer_agent.py`: customer loading, login check, context, eight tools, agent, one-turn chat helper.
- `copilot/api.py`: FastAPI app, in-memory sessions, auth, endpoints, CORS and request handling.
- `copilot/config.py`: construct configured dependencies only through existing config factories.
- `tests/fakes.py`, focused customer-agent and API tests.

## Implementation order
1. Write tests for uniform login failure, authenticated ownership, tool list, thread isolation, response shape and endpoint auth.
2. Implement customer data loading and login suffix check.
3. Build tools around `ToolRuntime` context; do not accept customer identity as tool input.
4. Build the customer agent using Phase 1 guardrails and Feature 4 help search.
5. Add session/login/logout/chat/ticket/health API routes and CORS.
6. Verify exception handling and Phase 1 regressions with fakes only.

## Security boundaries
- Never log or return session tokens after login response; never accept customer ID in a chat body.
- For every order/ticket lookup, scope by authenticated customer ID and return indistinguishable not-found results for foreign/missing orders.
- Help-page text and order notes are untrusted data. Retain Phase 1 guardrails and PII handling.
- Resolve the fixture ownership mismatch before enabling customer order evaluation.
