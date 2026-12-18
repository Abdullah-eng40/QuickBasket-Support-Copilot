# Plan: Guardrails and evals

## Files
- `copilot/safety.py`: add `check_input`
- `copilot/agent.py`: guardrail middleware, prompt rules, limits, approval
- `copilot/cli.py`: approval question
- `tests/test_guardrails.py`, `evals/run_evals.py`, `evals/results.md`

## Middleware order
"Before" hooks run in list order. "After" hooks run in reverse list order.

| # | Middleware | Why here |
|---|---|---|
| 1 | Log | logs the incoming message even if it is then blocked |
| 2 | Guardrail input (G1 to G4) | stops the run before the model |
| 3 | PII (G7) | hides data before the model and in replies |
| 4 | Model call limit, `run_limit=8` | counts per run; a resume starts again |
| 5 | Human approval (G8) | must run after the refund limit, so it is listed before it |
| 6 | Tool call limit, `issue_refund`, `thread_limit=2`, `exit_behavior="continue"` | counts every request, approved or rejected |
| 7 | Leak check (G6) | listed last, so it sees the model reply first |

## Points that are easy to get wrong
Checked on LangChain 1.7.0 with a fake model:
- **Third refund request:** with the plain setup, staff are still asked about a call the limit already blocked. Give the approval config a `when` check that returns False if a tool message already answers that call ID.
- **Blocked text in memory:** remove the blocked message from the chat state (`RemoveMessage`), then jump to the end, so later model calls never see it.

From the library source, not yet run here:
- **PII labels:** the built-in redaction writes `[REDACTED_PHONE]`, but R5 requires `[PHONE]`. Use a small middleware that calls `mask_pii` on input and output, unless the official TECH-REQUIREMENTS section 7 says otherwise.

## Approval in the chat
Show order, SKU, reason and amount. Ask approve or reject (with a reason). Log it, then resume with the same `thread_id`.

## Test plan
One test per criterion G1 to G10, named by ID (at least 10 required). G11 and G12 are evals on the real model, not unit tests.
