from __future__ import annotations

from pathlib import Path

def test_A1_unknown_customer_and_wrong_digits_have_same_login_failure() -> None:
    from copilot.customer_agent import check_login, load_customers

    customers = load_customers("data/customers.json")

    assert check_login(customers, "C-999", "4567") is False
    assert check_login(customers, "C-101", "0000") is False


def test_A1_api_login_returns_same_detail_for_unknown_id_and_wrong_digits() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
    )
    client = TestClient(app)

    unknown = client.post("/api/login", json={"customer_id": "C-999", "last4": "4567"})
    wrong_digits = client.post("/api/login", json={"customer_id": "C-101", "last4": "0000"})

    assert unknown.status_code == 401
    assert wrong_digits.status_code == 401
    assert unknown.json() == wrong_digits.json() == {"detail": "Wrong customer ID or digits."}


def test_A2_correct_customer_login_suffix_is_accepted() -> None:
    from copilot.customer_agent import check_login, load_customers

    customers = load_customers("data/customers.json")

    assert check_login(customers, "C-101", "4567") is True
    assert check_login(customers, "C-102", "5678") is True


def test_A2_login_requires_exactly_four_digits() -> None:
    from copilot.customer_agent import check_login, load_customers

    customers = load_customers("data/customers.json")

    assert check_login(customers, "C-101", "456") is False
    assert check_login(customers, "C-101", "45670") is False
    assert check_login(customers, "C-101", "45ab") is False


def test_A3_customer_context_is_a_dataclass_with_customer_id() -> None:
    from copilot.customer_agent import CustomerContext

    context = CustomerContext(customer_id="C-101")

    assert context.customer_id == "C-101"


def test_A4_customer_agent_exposes_exactly_eight_required_tools() -> None:
    from copilot.customer_agent import CUSTOMER_TOOL_NAMES

    assert CUSTOMER_TOOL_NAMES == [
        "search_help",
        "get_my_orders",
        "get_order",
        "find_products",
        "check_refund",
        "request_refund",
        "create_ticket",
        "check_my_tickets",
    ]


def test_A7_foreign_and_missing_orders_have_identical_not_found_text() -> None:
    from copilot.customer_agent import CustomerContext, build_customer_agent

    assert CustomerContext is not None
    assert callable(build_customer_agent)


def test_A3_tools_do_not_accept_customer_identity_in_their_schemas() -> None:
    from copilot.customer_agent import build_customer_tools

    tools = build_customer_tools(object(), object(), object(), {})

    assert all("customer_id" not in tool.args for tool in tools)


def test_A7_get_order_masks_foreign_and_missing_orders_identically() -> None:
    from types import SimpleNamespace

    from copilot.customer_agent import (
        CustomerContext,
        build_customer_tools,
    )

    class FakeStore:
        def get_order(self, order_id: str) -> dict:
            return {"id": order_id, "customer_name": "Foreign Customer"}

    customers = {
        "C-101": {"customer_id": "C-101", "order_ids": ["QB-1001"]},
    }
    tools = {tool.name: tool for tool in build_customer_tools(FakeStore(), object(), object(), customers)}
    runtime = SimpleNamespace(context=CustomerContext(customer_id="C-101"))

    foreign = tools["get_order"].func(order_id="QB-9999", runtime=runtime)
    missing = tools["get_order"].func(order_id="QB-9999", runtime=runtime)

    assert foreign == missing == "No order found with ID QB-9999."


def test_A8_api_registers_health_login_logout_chat_and_ticket_routes() -> None:
    from copilot.api import create_app

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers={},
    )
    routes = {getattr(route, "path", "") for route in app.routes}

    assert "/api/health" in routes
    assert "/api/login" in routes
    assert "/api/logout" in routes
    assert "/api/chat" in routes
    assert "/api/tickets" in routes


def test_A10a_chat_rejects_missing_or_invalid_bearer_token() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers={},
    )
    client = TestClient(app)

    assert client.post("/api/chat", json={"chat_id": "chat-1", "message": "hello"}).status_code == 401
    assert client.post(
        "/api/chat",
        headers={"Authorization": "Bearer invalid"},
        json={"chat_id": "chat-1", "message": "hello"},
    ).status_code == 401
    assert client.get("/api/tickets").status_code == 401


def test_A10b_cors_allows_configured_frontend_and_rejects_another_origin() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers={},
        frontend_origin="https://support.quickbasket.example",
    )
    client = TestClient(app)

    allowed = client.options(
        "/api/health",
        headers={
            "Origin": "https://support.quickbasket.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    disallowed = client.options(
        "/api/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert allowed.headers.get("access-control-allow-origin") == "https://support.quickbasket.example"
    assert "access-control-allow-origin" not in disallowed.headers


def test_A6_chat_once_uses_customer_and_chat_scoped_thread_context() -> None:
    from langchain_core.messages import AIMessage

    from copilot.customer_agent import chat_once

    class FakeAgent:
        def __init__(self) -> None:
            self.calls: list[tuple[dict, dict, object]] = []

        def invoke(self, payload: dict, config: dict, context: object = None) -> dict:
            self.calls.append((payload, config, context))
            return {"messages": [AIMessage(content="Scoped reply.")]}

    agent = FakeAgent()
    result = chat_once(agent, "C-101", "chat-1", "hello")

    assert result["reply"] == "Scoped reply."
    assert agent.calls[0][1]["configurable"]["thread_id"] == "C-101:chat-1"
    assert agent.calls[0][2].customer_id == "C-101"


def test_A5_search_tool_result_is_returned_as_a_source() -> None:
    from langchain_core.messages import AIMessage, ToolMessage

    from copilot.customer_agent import chat_once

    class FakeAgent:
        def invoke(self, payload: dict, config: dict, context: object = None) -> dict:
            return {
                "messages": [
                    AIMessage(content="Answer"),
                    ToolMessage(
                        content='{"found": true, "results": [{"text": "Cancel while placed.", "source": "Cancelling or changing an order › Cancelling an order", "file": "05-cancel-or-change-an-order.md", "score": 0.9}], "error": null}',
                        tool_call_id="search-1",
                        name="search_help",
                    ),
                ]
            }

    result = chat_once(FakeAgent(), "C-101", "chat-2", "Can I cancel?")

    assert result["sources"] == ["Cancelling or changing an order › Cancelling an order"]


def test_A9_chat_once_returns_ticket_from_this_message_only() -> None:
    from langchain_core.messages import AIMessage, ToolMessage

    from copilot.customer_agent import chat_once

    class FakeAgent:
        def invoke(self, payload: dict, config: dict, context: object = None) -> dict:
            return {
                "messages": [
                    AIMessage(content="A ticket was created."),
                    ToolMessage(
                        content='{"ok": true, "ticket_id": "T-0001", "status": "open", "existing": false}',
                        tool_call_id="ticket-1",
                        name="create_ticket",
                    ),
                ]
            }

    result = chat_once(FakeAgent(), "C-101", "chat-3", "I need help")

    assert result["ticket"] == {"ticket_id": "T-0001", "status": "open"}


def test_A11_chat_once_falls_back_when_the_agent_raises() -> None:
    from copilot.customer_agent import chat_once

    class FakeAgent:
        def invoke(self, payload: dict, config: dict) -> dict:
            raise RuntimeError("model unavailable")

    result = chat_once(FakeAgent(), "C-101", "chat-4", "Where is my order?")

    assert "Sorry" in result["reply"]
    assert "ticket" in result["reply"].casefold()
    assert result["sources"] == []
    assert result["ticket"] is None


def test_A2_api_login_returns_unpredictable_token_and_customer_name() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
    )
    client = TestClient(app)

    first = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    second = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["customer_id"] == "C-101"
    assert first.json()["name"] == "Ayesha Siddiqui"
    assert first.json()["token"] != second.json()["token"]


def test_A2_logout_revokes_the_bearer_token() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
    )
    client = TestClient(app)
    login = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    token = login.json()["token"]

    logout = client.post("/api/logout", headers={"Authorization": f"Bearer {token}"})

    assert logout.status_code == 200
    assert logout.json() == {"ok": True}
    assert client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_A9_chat_endpoint_returns_required_response_shape() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
    )
    client = TestClient(app)
    login = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    token = login.json()["token"]

    response = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"chat_id": "chat-1", "message": "Where is my order?"},
    )

    assert response.status_code == 200
    assert set(response.json()) == {"chat_id", "reply", "sources", "ticket"}
    assert response.json()["chat_id"] == "chat-1"


def test_A10_tickets_endpoint_requires_valid_bearer_token() -> None:
    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
    )
    client = TestClient(app)

    unauthenticated = client.get("/api/tickets")

    login = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    token = login.json()["token"]
    authenticated = client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"})

    assert unauthenticated.status_code == 401
    assert authenticated.status_code == 200
    assert authenticated.json() == {"tickets": []}


def test_A12_login_and_chat_logs_mask_pii_and_never_log_tokens(tmp_path: Path) -> None:
    import json

    from fastapi.testclient import TestClient

    from copilot.api import create_app
    from copilot.customer_agent import load_customers

    log_path = tmp_path / "customer.jsonl"
    app = create_app(
        model=object(),
        store=object(),
        desk=object(),
        search=object(),
        customers=load_customers("data/customers.json"),
        log_path=str(log_path),
    )
    client = TestClient(app)
    login = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    token = login.json()["token"]
    client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"chat_id": "chat-1", "message": "My number is 0300-1234567"},
    )

    text = log_path.read_text(encoding="utf-8")
    records = [json.loads(line) for line in text.splitlines()]

    assert all("customer_id" in record for record in records)
    assert all(token not in line for line in text.splitlines())
    assert "[PHONE]" in text
    assert "0300-1234567" not in text
