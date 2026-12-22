# QuickBasket Support Copilot

A terminal support assistant for QuickBasket staff. It uses store fixtures to look up orders, search products, check refunds, and create support tickets, with chat history and masked JSONL logs.

## Features

- [x] Project setup and store tools
- [x] Support chat agent and activity logs
- [ ] Guardrails and evaluations (in progress)
- [ ] Bonus: ticket triage
- [ ] Bonus: client change card
- [ ] Bonus: backend (FastAPI)
- [ ] Bonus: frontend
- [ ] Bonus: tracing (LangSmith)
- [ ] Bonus: GitHub test check

## Setup

Python 3.12 or 3.13 is required. Create and activate a virtual environment, install dependencies, and copy `.env.example` to `.env`. Set `GOOGLE_API_KEY` in `.env`; keep the key out of source control.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

## Run

```powershell
python -m copilot.cli chat
python -m copilot.cli logs
python -m copilot.cli logs --last 20
```

Enter `new` during chat to start a separate conversation, or `exit` to quit.

## Tests

```powershell
python -m pytest
```

Tests use a scripted fake model and do not need a model API key or network access.

## Guardrails

Feature 3 is in progress. It will check messages before the model, including empty input, length, and the client’s jailbreak phrase list.
It will remove customer personal data from messages and replies, check replies for the protected canary, and track repeated blocks.
Refunds will pause for staff approval and remain subject to the store’s Python refund rules.

## Eval scores

Not run yet. Results will be recorded in `evals/results.md` after the eval runner is implemented.

## Made by

Abdullah Idrees · SMIT BootCamp 8.0
