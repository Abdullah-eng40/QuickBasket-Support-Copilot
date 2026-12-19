import argparse
import uuid
from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from copilot.agent import build_agent
from copilot.config import get_model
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

        stream = agent.stream(
            {"messages": [HumanMessage(content=user_text)]},
            config={"configurable": {"thread_id": chat_id}},
            stream_mode="updates",
        )
        for update in stream:
            _print_stream_step(update)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="copilot")
    parser.add_argument("command", choices=("chat",))
    args = parser.parse_args(argv)
    if args.command == "chat":
        _chat()


if __name__ == "__main__":
    main()
