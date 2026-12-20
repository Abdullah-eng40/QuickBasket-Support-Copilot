import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


def _log_event(
    log_path: Path,
    event: str,
    chat_id: str = "chat-1",
    level: str = "INFO",
    **fields: Any,
) -> None:
    from copilot.logs import log_event

    log_event(event, chat_id, level=level, log_path=log_path, **fields)


def _read_events(log_path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]


def test_L1_writes_one_json_object_per_event_to_one_file(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "message_in", message="Hello")
    _log_event(log_path, "message_out", message="Hi")

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all(isinstance(json.loads(line), dict) for line in lines)


def test_L2_each_event_has_time_level_event_and_chat_id(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "message_in", chat_id="chat-abc")

    event = _read_events(log_path)[0]
    assert event["time"]
    assert event["level"] == "INFO"
    assert event["event"] == "message_in"
    assert event["chat_id"] == "chat-abc"


def test_L3a_logs_inbound_and_outbound_messages_at_info_level(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "message_in", message="Hello")
    _log_event(log_path, "message_out", message="Hi")

    assert [(event["event"], event["level"]) for event in _read_events(log_path)] == [
        ("message_in", "INFO"),
        ("message_out", "INFO"),
    ]


def test_L3b_logs_tool_failure_as_error(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "error", level="ERROR", error="tool failed")

    event = _read_events(log_path)[0]
    assert event["event"] == "error"
    assert event["level"] == "ERROR"


def test_L4a_masks_phone_numbers_in_log_content(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "message_in", message="My number is 0300-1234567")

    log_text = log_path.read_text(encoding="utf-8")
    assert "[PHONE]" in log_text
    assert "0300-1234567" not in log_text


def test_L4b_truncates_messages_to_five_hundred_characters(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "message_in", message="a" * 500)
    _log_event(log_path, "message_in", message="b" * 501)

    messages = [event["message"] for event in _read_events(log_path)]
    assert messages[0] == "a" * 500
    assert messages[1] == "b" * 500


def test_L4c_never_logs_an_api_key(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"
    fake_key = "AIzaSyDUMMY_FOR_TEST_ONLY"

    _log_event(log_path, "message_in", message=fake_key)

    assert fake_key not in log_path.read_text(encoding="utf-8")


def test_L5_logs_tool_inputs_success_and_duration(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(
        log_path,
        "tool_call",
        tool="get_order",
        inputs={"order_id": "qb1005"},
        success=True,
        duration_ms=12,
    )

    event = _read_events(log_path)[0]
    assert event["tool"] == "get_order"
    assert event["inputs"] == {"order_id": "qb1005"}
    assert event["success"] is True
    assert event["duration_ms"] == 12


def test_L6_logs_approval_decisions_and_reasons(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    _log_event(log_path, "approval", decision="approve", reason="Within policy")
    _log_event(log_path, "approval", decision="reject", reason="Outside policy")

    decisions = _read_events(log_path)
    assert [(event["decision"], event["reason"]) for event in decisions] == [
        ("approve", "Within policy"),
        ("reject", "Outside policy"),
    ]


def test_L7_summarizes_each_event_count_exactly(tmp_path: Path) -> None:
    from copilot.logs import summarize_logs

    log_path = tmp_path / "copilot.jsonl"
    _log_event(log_path, "message_in")
    _log_event(log_path, "message_out")
    _log_event(log_path, "tool_call", success=True)
    _log_event(log_path, "tool_call", success=False)
    _log_event(log_path, "guardrail_blocked", level="WARNING")
    _log_event(log_path, "prompt_leak_blocked", level="WARNING")
    _log_event(log_path, "approval", decision="approve")
    _log_event(log_path, "approval", decision="reject", reason="Needs review")
    _log_event(log_path, "error", level="ERROR")

    summary = summarize_logs(log_path)

    assert summary == {
        "messages_in": 1,
        "messages_out": 1,
        "tool_calls": 2,
        "tool_errors": 1,
        "blocked_messages": 2,
        "refunds_approved": 1,
        "refunds_rejected": 1,
        "errors": 1,
    }


def _run_logs_command(project_root: Path, log_path: Path, arguments: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["COPILOT_LOG_PATH"] = str(log_path)
    env["PYTHONPATH"] = str(project_root)
    return subprocess.run(
        [sys.executable, "-m", "copilot.cli", "logs", *arguments],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_L8_logs_command_shows_summary_and_recent_lines(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    log_path = tmp_path / "copilot.jsonl"
    log_path.write_text(
        '{"time":"2026-12-21T00:00:00","level":"INFO","event":"message_in","chat_id":"chat-1","message":"Test entry"}\n',
        encoding="utf-8",
    )

    summary = _run_logs_command(project_root, log_path, [])
    recent = _run_logs_command(project_root, log_path, ["--last", "20"])

    assert summary.returncode == 0
    assert recent.returncode == 0
    assert "messages_in" in summary.stdout
    assert "message_in" in recent.stdout
    assert "Test entry" in recent.stdout


def test_L8_logs_command_shows_zero_summary_when_file_is_missing(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    result = _run_logs_command(project_root, tmp_path / "missing.jsonl", [])

    assert result.returncode == 0
    assert '"messages_in": 0' in result.stdout
