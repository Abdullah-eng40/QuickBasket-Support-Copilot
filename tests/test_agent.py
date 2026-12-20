from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from copilot.store import Store
from tests.fakes import ScriptedChatModel


def _tool_call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


def _build_agent(model: ScriptedChatModel, store: Any) -> Any:
    from copilot.agent import build_agent

    return build_agent(model, store)


def _run(agent: Any, message: str, thread_id: str = "chat-1") -> dict[str, Any]:
    return agent.invoke(
        {"messages": [HumanMessage(content=message)]},
        config={"configurable": {"thread_id": thread_id}},
    )


def test_R24a_agent_exposes_exactly_the_five_required_tools() -> None:
    model = ScriptedChatModel([AIMessage(content="Done")])

    agent = _build_agent(model, Store())

    assert set(agent.nodes["tools"].bound.tools_by_name) == {
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    }


def test_R24b_get_order_tool_runs_and_result_returns_to_model_history() -> None:
    model = ScriptedChatModel(
        [
            _tool_call("get_order", {"order_id": "qb1005"}, "call-1"),
            AIMessage(content="The order is delivered."),
        ]
    )
    agent = _build_agent(model, Store())

    result = _run(agent, "Where is order qb1005?")

    tool_messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]
    assert len(tool_messages) == 1
    assert "QB-1005" in str(tool_messages[0].content)
    assert any(isinstance(message, ToolMessage) for message in model.received_messages[-1])


def test_R24c_each_remaining_read_or_create_tool_uses_the_passed_store() -> None:
    model = ScriptedChatModel(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "find_products", "args": {"query": "almond"}, "id": "call-1", "type": "tool_call"},
                    {"name": "check_refund", "args": {"order_id": "QB-1003", "sku": "E-401", "reason": "damaged"}, "id": "call-2", "type": "tool_call"},
                    {"name": "create_ticket", "args": {"summary": "Please follow up", "category": "other", "priority": "normal"}, "id": "call-3", "type": "tool_call"},
                ],
            ),
            AIMessage(content="I checked those requests."),
        ]
    )
    store = Store()
    agent = _build_agent(model, store)

    result = _run(agent, "Search almond, check the kettle refund, and make a ticket.")

    assert len([message for message in result["messages"] if isinstance(message, ToolMessage)]) == 3
    assert store.tickets[0]["summary"] == "Please follow up"


def test_R25_agent_prompt_includes_policy_date_and_behavior_rules() -> None:
    model = ScriptedChatModel([AIMessage(content="How can I help?")])
    agent = _build_agent(model, Store())

    _run(agent, "Hello")

    prompt = str(model.received_messages[0][0].content)
    assert "2026-12-21" in prompt
    assert "use tools for every order fact" in prompt.casefold()
    assert "never invent" in prompt.casefold()


def test_R26a_same_thread_retains_the_first_message() -> None:
    model = ScriptedChatModel([AIMessage(content="Noted."), AIMessage(content="Delivered.")])
    agent = _build_agent(model, Store())

    _run(agent, "My order is QB-1005.", thread_id="same-chat")
    _run(agent, "Where is it?", thread_id="same-chat")

    second_call_text = str(model.received_messages[1])
    assert "QB-1005" in second_call_text


def test_R26b_different_thread_does_not_receive_first_chat_history() -> None:
    model = ScriptedChatModel([AIMessage(content="Noted."), AIMessage(content="How can I help?")])
    agent = _build_agent(model, Store())

    _run(agent, "My order is QB-1005.", thread_id="first-chat")
    _run(agent, "What is my order number?", thread_id="second-chat")

    second_call_text = str(model.received_messages[1])
    assert "QB-1005" not in second_call_text


def test_R27a_chat_command_shows_tool_step_before_final_reply(monkeypatch: Any, capsys: Any) -> None:
    from copilot import cli

    model = ScriptedChatModel(
        [_tool_call("get_order", {"order_id": "qb1005"}, "call-1"), AIMessage(content="Order found.")]
    )
    monkeypatch.setattr(cli, "get_model", lambda: model)
    monkeypatch.setattr(cli, "Store", Store)
    user_inputs = iter(["Where is qb1005?", "exit"])
    monkeypatch.setattr("builtins.input", lambda _: next(user_inputs))

    cli.main(["chat"])

    output = capsys.readouterr().out
    assert "get_order" in output
    assert output.index("get_order") < output.index("Order found.")


def test_R27b_new_starts_a_new_chat_and_exit_ends(monkeypatch: Any, capsys: Any) -> None:
    from copilot import cli

    model = ScriptedChatModel([AIMessage(content="Hello."), AIMessage(content="Goodbye.")])
    user_inputs = iter(["Hello", "new", "Hello again", "exit"])
    monkeypatch.setattr(cli, "get_model", lambda: model)
    monkeypatch.setattr(cli, "Store", Store)
    monkeypatch.setattr("builtins.input", lambda _: next(user_inputs))

    cli.main(["chat"])

    output = capsys.readouterr().out
    assert output.count("Chat ID") >= 2
    assert "Goodbye." in output


def test_R28_tool_error_is_logged_and_next_message_can_continue(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    from copilot.logs import summarize_logs

    monkeypatch.setenv("COPILOT_LOG_PATH", str(tmp_path / "copilot.jsonl"))

    class BrokenStore(Store):
        def get_order(self, order_id: str) -> dict[str, Any] | None:
            raise RuntimeError("fixture tool failure")

    model = ScriptedChatModel(
        [
            _tool_call("get_order", {"order_id": "QB-1005"}, "call-1"),
            AIMessage(content="Sorry, I could not check that order. I can create a ticket."),
            AIMessage(content="The next request works."),
        ]
    )
    agent = _build_agent(model, BrokenStore())

    first = _run(agent, "Where is QB-1005?", thread_id="error-chat")
    second = _run(agent, "Can you help with something else?", thread_id="error-chat")

    assert "Sorry" in str(first["messages"][-1].content)
    assert "next request works" in str(second["messages"][-1].content)
    assert summarize_logs(tmp_path / "copilot.jsonl")["errors"] >= 1


def test_L3_and_L5_agent_run_logs_messages_and_tool_call(tmp_path: Path, monkeypatch: Any) -> None:
    import json

    monkeypatch.setenv("COPILOT_LOG_PATH", str(tmp_path / "copilot.jsonl"))
    model = ScriptedChatModel(
        [_tool_call("get_order", {"order_id": "QB-1005"}, "call-1"), AIMessage(content="Order found.")]
    )
    agent = _build_agent(model, Store())

    _run(agent, "Where is QB-1005?", thread_id="logging-chat")

    events = [json.loads(line) for line in (tmp_path / "copilot.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [event["event"] for event in events] == ["message_in", "tool_call", "message_out"]
    tool_event = events[1]
    assert tool_event["tool"] == "get_order"
    assert tool_event["inputs"] == {"order_id": "QB-1005"}
    assert tool_event["success"] is True
    assert tool_event["duration_ms"] >= 0


def test_R29_source_has_no_model_id_or_api_key() -> None:
    import re

    project_root = Path(__file__).resolve().parents[1]
    source = "\n".join(path.read_text(encoding="utf-8") for path in (project_root / "copilot").glob("*.py"))

    assert "gemini-3.8-flash" not in source
    assert re.search(r"AIza[0-9A-Za-z_-]{30,}", source) is None
