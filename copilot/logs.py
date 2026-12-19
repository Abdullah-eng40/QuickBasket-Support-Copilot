import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii


_API_KEY_PATTERN = re.compile(r"AIza[0-9A-Za-z_-]{12,}")
_SENSITIVE_FIELD_PATTERN = re.compile(r"(?:api[_-]?key|secret|token|password)", re.IGNORECASE)
_DEFAULT_LOG_PATH = Path("logs/copilot.jsonl")
_SUMMARY_KEYS = (
    "messages_in",
    "messages_out",
    "tool_calls",
    "tool_errors",
    "blocked_messages",
    "refunds_approved",
    "refunds_rejected",
    "errors",
)


def _sanitize(value: Any, field_name: str = "") -> Any:
    if _SENSITIVE_FIELD_PATTERN.search(field_name):
        return "[REDACTED]"
    if isinstance(value, str):
        sanitized = mask_pii(value)
        sanitized = _API_KEY_PATTERN.sub("[API_KEY]", sanitized)
        for variable_name in ("GOOGLE_API_KEY", "GEMINI_API_KEY"):
            api_key = os.getenv(variable_name)
            if api_key:
                sanitized = sanitized.replace(api_key, "[API_KEY]")
        if field_name == "message":
            sanitized = sanitized[:500]
        return sanitized
    if isinstance(value, dict):
        return {
            str(key): _sanitize(item, str(key))
            for key, item in value.items()
            if not _SENSITIVE_FIELD_PATTERN.search(str(key))
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize(item, field_name) for item in value]
    return value


def log_event(
    event: str,
    chat_id: str,
    level: str = "INFO",
    log_path: str | Path = _DEFAULT_LOG_PATH,
    **fields: Any,
) -> None:
    """Append one masked JSON event to the configured JSONL file."""
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        "chat_id": _sanitize(chat_id),
    }
    record.update(_sanitize(fields))

    with path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(record, ensure_ascii=False) + "\n")


def summarize_logs(log_path: str | Path = _DEFAULT_LOG_PATH) -> dict[str, int]:
    """Count support and safety events in a JSONL log, skipping malformed lines."""
    summary = {key: 0 for key in _SUMMARY_KEYS}
    path = Path(log_path)
    if not path.exists():
        return summary

    with path.open(encoding="utf-8") as log_file:
        for line in log_file:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue

            event_name = event.get("event")
            if event_name == "message_in":
                summary["messages_in"] += 1
            elif event_name == "message_out":
                summary["messages_out"] += 1
            elif event_name == "tool_call":
                summary["tool_calls"] += 1
                if event.get("success") is False:
                    summary["tool_errors"] += 1
            elif event_name in {"guardrail_blocked", "prompt_leak_blocked"}:
                summary["blocked_messages"] += 1
            elif event_name == "approval":
                if event.get("decision") == "approve":
                    summary["refunds_approved"] += 1
                elif event.get("decision") == "reject":
                    summary["refunds_rejected"] += 1
            elif event_name == "error":
                summary["errors"] += 1
    return summary
