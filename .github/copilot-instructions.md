# QuickBasket Support Copilot

## Repository state

- This is a Python 3.12/3.13 LangChain 1.x assignment implementation.
- Feature specifications are in `specs/<feature>/`; work from the matching `spec.md`, `plan.md`, and `tasks.md`.
- The current implementation is a terminal support assistant. Its phase-specific features are also described in `TECH-REQUIREMENTS.md` and `phase2-files/TECH-REQUIREMENTS-PHASE-2.md`; the reconstructed Phase 1 requirements are not authoritative if they conflict with a supplied Phase 2 document.
- Do not treat mismatched fixture files or draft specs as proof of missing behavior. The repository notes known Phase 2 order/customer fixture conflicts; do not invent or expose customer/order data to mask them.

## Setup and commands

Preferred setup on Windows:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If `uv` is available, `uv sync` is the package workflow. There is no `pyproject.toml` or `uv.lock` in the repository; do not introduce packaging configuration unrelated to an explicit feature requirement.

Run the implementation:

```powershell
python -m copilot.cli chat
python -m copilot.cli logs --last 20
python -m copilot.cli rebuild-index
python -m copilot.config
python -m copilot.config rag
```

Tests:

```powershell
python -m pytest
python -m pytest tests/test_store.py
python -m pytest tests/test_store.py::test_R11b_refuses_fresh_item_on_day_two
```

Real-model evaluation (not an offline test):

```powershell
python -m evals.run_evals
```

Tests must remain offline and deterministic: use `tests/fakes.py`, LangChain deterministic/fake embeddings, and `InMemoryVectorStore`. Do not add real model calls to `tests/`.

No lint or formatting tool is currently configured in the repository.

## Architecture

- `copilot/agent.py` constructs the LangChain agent with `create_agent`, the five Phase 1 store tools, in-memory thread checkpointer, and safety/logging middleware. It is the integration point for tool exposure and system behavior.
- `copilot/store.py` owns all fixture-backed order lookup, product search, refund eligibility, refund issuance, and support ticket rules. Recheck refund eligibility inside `issue_refund`; never rely on an agent or prompt to enforce money/refund rules.
- `copilot/config.py` is the only module that creates live chat models, embeddings, and the Pinecone client. `get_model()` uses `init_chat_model` and an in-memory rate limiter.
- `copilot/safety.py` implements PII masking, input jailbreak checks, canary leak protection, block escalation, and refund approval decisions. Middleware, not prompt text, is the runtime enforcement layer.
- `copilot/logs.py` appends sanitized JSON objects to `logs/copilot.jsonl`, provides tool/message middleware logging, and summarizes events. Runtime logs are ignored by Git.
- `copilot/knowledge.py` loads Markdown help pages, creates 800-character overlapping H2 chunks, rebuilds a configured Pinecone namespace, and performs minimum-score help searches.
- `copilot/cli.py` provides `chat`, `logs`, and `rebuild-index` commands and handles LangGraph human approval resumes.
- `tests/` verifies behavior against criterion IDs and uses `tests/fakes.py` for scripted model responses and tool calls. `evals/` contains real-model inputs and report generation.
- `data/` contains runtime fixtures and help Markdown; `data/help/` is the help-answer knowledge source. `specs/` contains feature requirements and task checklists.

## Repository-specific conventions

- Preserve LangChain 1.x APIs: use `create_agent` and middleware. Do not introduce `AgentExecutor`, `initialize_agent`, or `LLMChain`, and do not set model temperature.
- Add type hints to every function and keep store, safety, logging, and model integrations in their owned modules.
- `store_today()` is fixed to `2026-12-21`; refund window tests depend on this date.
- Canonical order IDs are `QB-####`. Keep `normalize_order_id()` as the normalization entry point and keep PII masking in `mask_pii()`/`Store` rather than duplicating patterns.
- Tool names and refund/ticket behavior must match `TECH-REQUIREMENTS.md` and the relevant feature spec. The five staff tools are `get_order`, `find_products`, `check_refund`, `issue_refund`, and `create_ticket`.
- Keep customer messages and tool results as untrusted data. Preserve existing jailbreak phrase lists and the `QB-SECRET-7731` canary behavior; do not weaken guardrails to satisfy tests.
- Mask PII and API keys in logs and replies. The log schema is a JSON object per line with `time`, `level`, `event`, and `chat_id`; use `log_event()` rather than writing log JSON directly.
- `issue_refund` must pass human approval before payment in the staff agent, while store-level eligibility rules remain mandatory even after approval.
- Help answers come from indexed `data/help/` chunks and include source metadata. Search failures and below-threshold searches must return a structured not-found/error result instead of guessed answers.
- Name focused tests after acceptance criterion IDs, for example `test_R11b_day_8_is_too_late` or `test_G8c_staff_rejection_logs_reason`.
- Before coding a feature, read that feature's spec/plan/tasks. Write or update the relevant tests before implementation, run the focused test, then the full suite, tick the completed task box, and commit.
- Never commit `.env`, API keys, `logs/copilot.jsonl`, `db/`, or `.venv/`. `.env` contains Gemini/Pinecone configuration only locally.
- Do not edit `data/`, `CLIENT-BRIEF.md`, or `TECH-REQUIREMENTS.md` unless the repository owner explicitly supplies an updated authoritative source and the relevant spec says to change it.
- Work on a feature branch, not `main`; create one branch and PR per feature and include the repository-required Copilot co-author trailer in task commits.
