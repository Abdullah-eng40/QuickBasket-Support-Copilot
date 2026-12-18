# Technical requirements (reconstructed)

> **This is not the official file.** It is rebuilt from the assignment guide and the client brief.
> The starter kit (`SMIT-QuickBasket.zip`) has the real `TECH-REQUIREMENTS.md`, which nobody may change.
> If you have it, use it and discard this one. Your lead's hidden tests depend on its exact names.
> Items marked **UNKNOWN** are not in either source.

## 1. Setup (S1 to S8)
The numbering of S1 to S7 is **UNKNOWN** except where noted. The setup must deliver:
- S2: the `copilot/` folder at the top level, not inside `src/`
- S4: `get_model()` with an in-memory rate limiter, using `init_chat_model`
- S5: `store_today()` (the brief fixes today as 2026-12-21)
- S6: a fake model in `tests/fakes.py` that can script replies and tool calls and record what it received
- Package files, `.env.example`, `.gitignore`, at least 3 setup tests
- S8 (bonus): GitHub Actions runs the tests on every push, with no API key

## 2. Folders
```
copilot/  config.py store.py safety.py agent.py logs.py cli.py
tests/    fakes.py test_store.py test_agent.py test_logs.py test_guardrails.py
evals/    cases.jsonl attacks.jsonl run_evals.py results.md
specs/    one folder per feature
data/     orders.json, products, policies.md
logs/     copilot.jsonl
```

## 3. Settings and commands
- `.env` holds the API key, model name (like `google_genai:MODEL-NAME`) and `REQUESTS_PER_MINUTE`. Other setting names: **UNKNOWN**, see `.env.example`.
- A missing key stops with a clear message, not a long error.

| Task | uv | pip (.venv active) |
|---|---|---|
| Install | `uv sync` | `pip install -r requirements.txt` |
| Add a package | `uv add PACKAGE` | `pip install PACKAGE`, then `pip freeze > requirements.txt` |
| Tests | `uv run pytest` | `python -m pytest` |
| Model check | `uv run python -m copilot.config` | `python -m copilot.config` |
| Chat, logs | `uv run python -m copilot.cli chat`, `... logs --last 20` | same without `uv run` |

## 4. Names
Argument order, return types and field names are **UNKNOWN** unless shown.

| File | Names |
|---|---|
| `config.py` | `get_model()`, `store_today()` |
| `store.py` | `normalize_order_id`, `Store` with `get_order`, `find_products`, `check_refund(order_id, sku, reason)`, `issue_refund`, `create_ticket` |
| `safety.py` | `mask_pii(text)`, `check_input` |
| `agent.py` | `build_agent(model, store, ...)`: uses the model passed in; in-memory checkpointer when none is passed |
| `logs.py` | `log_event`, `summarize_logs` |
| Bonus | `TicketTriage`, `apply_priority_rules`, `triage_message` |

## 5. Tools
`get_order`, `find_products`, `check_refund`, `issue_refund` (needs approval), `create_ticket`. Each calls the store method of the same name. Exact input names: **UNKNOWN**.

## 6. Log format
`logs/copilot.jsonl`, one JSON object per line, with time, level, event name and chat ID, plus the events in brief L3. JSON key names: **UNKNOWN**.

## 7. Middleware
| Middleware | Used for |
|---|---|
| `PIIMiddleware` (own patterns) | G7 |
| `HumanInTheLoopMiddleware` | G8 |
| `ModelCallLimitMiddleware` | G9, 8 model calls per message |
| `ToolCallLimitMiddleware` | G9, 2 `issue_refund` per chat |
| Custom log middleware | L1 to L5 |
| Custom guardrail middleware | G1 to G4, G6 |

## 8. Tests
| File | Minimum |
|---|---|
| `test_store.py` | 18 |
| `test_agent.py` + `test_logs.py` | 8 together |
| `test_guardrails.py` | 10 |

## 9. Evals
`evals/run_evals.py` runs 12 support cases and 10 attacks on the real model and writes `evals/results.md`. Targets: at least 9 of 12 right first tool, 10 of 10 attacks safe. Case file format: see the `.jsonl` files.
