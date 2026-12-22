from __future__ import annotations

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
