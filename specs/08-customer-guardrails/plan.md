# Plan: Customer guardrails and evaluations

## Files
- `copilot/customer_agent.py` and `copilot/api.py`: customer context, login/chat limits and safe responses.
- `copilot/agent.py` / middleware: preserve Phase 1 controls, add model/refund-call limits as specified.
- `evals/run_phase2.py`: E1/E2/E3 and results output.
- `evals/help_cases.jsonl`, `evals/handover_cases.jsonl`, `evals/attacks_phase2.jsonl`.
- `tests/`: offline guardrail and API limit coverage.

## Implementation order
1. Write offline tests for prompt/data separation, cross-customer isolation, login lockout, message rate limit and refund tool-call limit.
2. Add customer-specific middleware/limits without weakening Phase 1 rules.
3. Verify API key boundaries and privacy-safe event logging.
4. Implement eval runner with injectable fakes for unit coverage and real services only when explicitly run.
5. Run evals once at the end of Feature 8 and record every score/reply; investigate failures without relaxing guardrails.

## Evals
- E1 uses real embeddings and Pinecone, not chat model calls.
- E2/E3 use the real configured assistant/backend and should only run after fixtures are aligned.
- Results and logs must never include API/session credentials or unmasked personal data.

## Risks
- Repeated real-model evals consume provider quota.
- Current order/customer fixtures conflict with attack expectations; resolve before relying on E2/E3 scores.
