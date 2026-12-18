# Plan: Support chat agent and logs

## Files
- `copilot/agent.py`: 5 tools, system prompt, `build_agent`
- `copilot/logs.py`: `log_event`, `summarize_logs`, log middleware
- `copilot/cli.py`: `chat`, `logs`
- `tests/test_agent.py`, `tests/test_logs.py`

## Design
- Tools are defined inside `build_agent`, so each uses the store passed in. Docstrings say what, when and each input.
- Use the given checkpointer, else an in-memory one. The CLI makes a new `thread_id` at start and on `new`.
- The log middleware logs `message_in` before the agent, `message_out` after it, and times each tool call.
- `log_event` masks every string (including nested inputs), removes the key, then cuts message text to 500. Mask before cutting, so a cut cannot leave half a number.
- Tool errors are caught with `ToolErrorMiddleware` or in the log middleware. Either way the failure is logged once.
- The CLI streams steps and prints the reply only after the run ends.
- Tests write logs to a temporary path.

## Test plan
One test per criterion, named by its ID (at least 8 required). R27 tests feed the CLI scripted input.
