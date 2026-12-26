import argparse
import json
import os
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import build_index
from copilot.logs import summarize_logs
from copilot.store import Store


def _new_chat_id() -> str:
    return str(uuid.uuid4())


def _print_stream_step(update: dict[str, Any]) -> None:
    for node_update in update.values():
        messages = node_update.get("messages", []) if isinstance(node_update, dict) else []
        if not isinstance(messages, list):
            messages = [messages]
        for message in messages:
            if isinstance(message, ToolMessage):
                print(f"Tool: {message.name or 'tool'}")
            elif isinstance(message, AIMessage) and not message.tool_calls and message.content:
                print(f"Copilot: {message.content}")


def _approval_decisions(interrupt: Any) -> list[dict[str, Any]]:
    value = getattr(interrupt, "value", {})
    action_requests = value.get("action_requests", []) if isinstance(value, dict) else []
    decisions: list[dict[str, Any]] = []
    for action in action_requests:
        print(f"Approval required: {action.get('name', 'tool')}")
        print(f"Details: {action.get('args', {})}")
        while True:
            choice = input("Type approve or reject: ").strip().casefold()
            if choice == "approve":
                decisions.append({"type": "approve"})
                break
            if choice == "reject":
                reason = input("Reason for rejection: ").strip()
                if reason:
                    decisions.append({"type": "reject", "message": reason})
                    break
                print("Please enter a reason for rejection.")
                continue
            print("Please type approve or reject.")
    return decisions


def _chat() -> None:
    agent = build_agent(get_model(), Store())
    chat_id = _new_chat_id()
    print(f"Chat ID: {chat_id}")

    while True:
        try:
            user_text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        command = user_text.casefold()
        if command == "exit":
            return
        if command == "new":
            chat_id = _new_chat_id()
            print(f"Chat ID: {chat_id}")
            continue
        if not user_text:
            continue

        config = {"configurable": {"thread_id": chat_id}}
        current_input: Any = {"messages": [HumanMessage(content=user_text)]}
        while True:
            needs_resume = False
            for update in agent.stream(current_input, config=config, stream_mode="updates"):
                if "__interrupt__" not in update:
                    _print_stream_step(update)
                    continue

                interrupts = update["__interrupt__"]
                decisions = [decision for item in interrupts for decision in _approval_decisions(item)]
                current_input = Command(resume={"decisions": decisions})
                needs_resume = True
                break
            if not needs_resume:
                break


def _read_log_records(log_path: Path) -> list[dict[str, Any]]:
    if not log_path.exists():
        return []

    records: list[dict[str, Any]] = []
    with log_path.open(encoding="utf-8") as log_file:
        for line in log_file:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
    return records


def _logs(last: int | None) -> None:
    log_path = Path(os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"))
    summary = summarize_logs(log_path)
    print("Log summary:")
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    if last is None:
        return
    if last < 0:
        raise ValueError("--last must be zero or a positive number.")

    print(f"Recent log entries (up to {last}):")
    for record in _read_log_records(log_path)[-last:] if last else []:
        timestamp = record.get("time", "unknown time")
        level = record.get("level", "unknown level")
        event = record.get("event", "unknown event")
        chat_id = record.get("chat_id", "unknown")
        details = {key: value for key, value in record.items() if key not in {"time", "level", "event", "chat_id"}}
        rendered_details = json.dumps(details, ensure_ascii=False)
        print(f"{timestamp} [{level}] {event} chat={chat_id} {rendered_details}")


def _rebuild_index() -> None:
    result = build_index(get_vector_client(), get_embeddings())
    print(f"Indexed {result['pages']} pages and {result['chunks']} chunks.")


def main(argv: Sequence[str] | None = None) -> None:
    arguments = list(argv) if argv is not None else sys.argv[1:]
    if arguments and arguments[0] == "staff":
        from copilot.staff_cli import main as staff_main

        staff_main(arguments[1:])
        return

    parser = argparse.ArgumentParser(prog="copilot")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("chat", help="start an interactive support chat")
    subparsers.add_parser("rebuild-index", help="rebuild the Pinecone help center index")
    logs_parser = subparsers.add_parser("logs", help="summarize recent support activity")
    logs_parser.add_argument("--last", type=int, help="show this many most recent log entries")
    subparsers.add_parser("staff", help="manage support tickets")
    args = parser.parse_args(arguments)
    if args.command == "chat":
        _chat()
    elif args.command == "logs":
        _logs(args.last)
    elif args.command == "rebuild-index":
        _rebuild_index()


if __name__ == "__main__":
    main()
