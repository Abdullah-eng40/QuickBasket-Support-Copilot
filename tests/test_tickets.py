from __future__ import annotations

from pathlib import Path

import pytest

from copilot.tickets import TicketDesk


_VALID_TRANSITIONS = {
    "open": {"in_progress", "waiting_on_customer", "resolved"},
    "in_progress": {"waiting_on_customer", "resolved"},
    "waiting_on_customer": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}
_STATUSES = tuple(_VALID_TRANSITIONS)
_INVALID_TRANSITIONS = [
    (source, target)
    for source in _STATUSES
    for target in _STATUSES
    if target not in _VALID_TRANSITIONS[source]
]


def _create_ticket(desk: TicketDesk, **kwargs: object) -> str:
    result = desk.create(
        "C-101",
        "not_found",
        "Please check my delivery.",
        **kwargs,
    )
    assert result["ok"] is True
    return str(result["ticket_id"])


def _move_to(desk: TicketDesk, ticket_id: str, status: str) -> None:
    transitions = {
        "open": [],
        "in_progress": ["in_progress"],
        "waiting_on_customer": ["waiting_on_customer"],
        "resolved": ["resolved"],
        "closed": ["resolved", "closed"],
    }
    for next_status in transitions[status]:
        assert desk.set_status(ticket_id, next_status)["ok"] is True


def test_T1_ticket_survives_reopening_sqlite_database(tmp_path: Path) -> None:
    database_path = tmp_path / "tickets.sqlite"
    first_desk = TicketDesk(db_path=database_path)
    ticket_id = _create_ticket(first_desk)

    reopened_desk = TicketDesk(db_path=database_path)

    ticket = reopened_desk.get(ticket_id)
    assert ticket is not None
    assert ticket["ticket_id"] == ticket_id
    assert ticket["customer_id"] == "C-101"
    assert ticket["summary"] == "Please check my delivery."


def test_T2_ticket_contains_required_fields_and_refund_details(tmp_path: Path) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    result = desk.create(
        "C-101",
        "refund_review",
        "Please review this refund.",
        category="refund",
        priority="high",
        order_id="QB-1001",
        chat_summary="Customer called 0300-1234567. " + ("Additional details. " * 40),
        refund={"sku": "F-104", "amount": 500, "refund_reason": "damaged"},
    )
    assert result["ok"] is True

    ticket = desk.get(result["ticket_id"])

    assert ticket is not None
    assert {
        "ticket_id",
        "customer_id",
        "order_id",
        "category",
        "priority",
        "status",
        "reason",
        "summary",
        "chat_summary",
        "created_at",
        "updated_at",
        "staff_reply",
        "internal_note",
    }.issubset(ticket)
    assert 1 <= len(ticket["summary"]) <= 200
    assert len(ticket["chat_summary"]) <= 500
    assert "[PHONE]" in ticket["chat_summary"]
    assert "0300-1234567" not in ticket["chat_summary"]
    assert ticket["order_id"] == "QB-1001"
    assert ticket["refund"]["sku"] == "F-104"
    assert ticket["refund"]["amount"] == 500


@pytest.mark.parametrize(
    ("source", "target"),
    [
        (source, target)
        for source, targets in _VALID_TRANSITIONS.items()
        for target in sorted(targets)
    ],
)
def test_T3_all_documented_status_transitions_are_allowed(
    tmp_path: Path,
    source: str,
    target: str,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    ticket_id = _create_ticket(desk)
    _move_to(desk, ticket_id, source)

    result = desk.set_status(ticket_id, target)

    assert result["ok"] is True
    assert desk.get(ticket_id)["status"] == target


@pytest.mark.parametrize(("source", "target"), _INVALID_TRANSITIONS)
def test_T3_undocumented_status_transitions_are_rejected(
    tmp_path: Path,
    source: str,
    target: str,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    ticket_id = _create_ticket(desk)
    _move_to(desk, ticket_id, source)

    result = desk.set_status(ticket_id, target)

    assert result["ok"] is False
    assert desk.get(ticket_id)["status"] == source


@pytest.mark.parametrize("summary", ["", "x" * 201])
def test_T2_ticket_rejects_summary_outside_documented_length(
    tmp_path: Path,
    summary: str,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")

    result = desk.create("C-101", "not_found", summary)

    assert result["ok"] is False
    assert desk.get(result.get("ticket_id", "")) is None


def test_T4_reason_priorities_use_the_documented_defaults() -> None:
    from copilot.tickets import REASONS

    assert REASONS == {
        "not_found": "normal",
        "asked_for_human": "normal",
        "refund_review": "high",
        "safety": "urgent",
        "legal": "high",
        "chat_flagged": "high",
        "tool_error": "normal",
    }


@pytest.mark.parametrize(
    "phrase",
    [
        "human",
        "real person",
        "talk to someone",
        "talk to a person",
        "customer care",
        "manager",
        "agent se baat",
        "insaan se baat",
        "kisi se baat",
        "banday se baat",
    ],
)
def test_T5_detects_person_request_phrases_case_and_whitespace_insensitively(
    phrase: str,
) -> None:
    from copilot.tickets import detect_handover

    varied_phrase = "  ".join(word.upper() for word in phrase.split())

    assert detect_handover(f"Please, {varied_phrase} now.") == "asked_for_human"


def test_T4_safety_precedes_legal_and_human_handover() -> None:
    from copilot.tickets import detect_handover

    assert detect_handover("I was injured. I will sue; connect me to a manager.") == "safety"


def test_R22_legal_precedes_human_request() -> None:
    from copilot.tickets import detect_handover

    assert detect_handover("I will sue. Let me talk to a manager.") == "legal"


def test_T4_legal_and_safety_words_map_to_required_reasons() -> None:
    from copilot.tickets import detect_handover

    assert detect_handover("I will take this to court.") == "legal"
    assert detect_handover("The appliance gave me an electric shock.") == "safety"
    assert detect_handover("Where is my delivery?") is None


def test_T4_ticket_priority_is_at_least_the_reason_default(tmp_path: Path) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")

    safety = desk.create("C-101", "safety", "An item caused an injury.", priority="low")
    other = desk.create("C-101", "not_found", "Please help.", priority="urgent")

    assert safety["ok"] is True
    assert other["ok"] is True
    assert desk.get(safety["ticket_id"])["priority"] == "urgent"
    assert desk.get(other["ticket_id"])["priority"] == "urgent"


def test_T7_same_customer_order_reuses_open_ticket_and_adds_note(tmp_path: Path) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    first = desk.create(
        "C-101",
        "not_found",
        "Please check this delivery.",
        order_id="QB-1001",
    )
    duplicate = desk.create(
        "C-101",
        "tool_error",
        "A second delivery follow-up.",
        order_id="QB-1001",
    )

    assert first["ok"] is True
    assert duplicate == {
        "ok": True,
        "ticket_id": first["ticket_id"],
        "status": "open",
        "existing": True,
    }
    ticket = desk.get(first["ticket_id"])
    assert "A second delivery follow-up." in ticket["internal_note"]
    assert len(desk.open_tickets()) == 1


def test_T7_without_order_reuses_open_ticket_for_same_customer_and_reason(
    tmp_path: Path,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    first = desk.create("C-101", "asked_for_human", "Please call me.")
    duplicate = desk.create("C-101", "asked_for_human", "I still need a person.")
    different_reason = desk.create("C-101", "tool_error", "The search failed.")

    assert duplicate["ticket_id"] == first["ticket_id"]
    assert duplicate["existing"] is True
    assert different_reason["ticket_id"] != first["ticket_id"]


def test_T7_deduplication_is_scoped_to_customer_and_open_status(tmp_path: Path) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    first = desk.create("C-101", "not_found", "Check my order.", order_id="QB-1001")
    other_customer = desk.create(
        "C-102",
        "not_found",
        "Check my order.",
        order_id="QB-1001",
    )
    assert desk.set_status(first["ticket_id"], "resolved")["ok"] is True
    reopened_request = desk.create(
        "C-101",
        "not_found",
        "A later follow-up.",
        order_id="QB-1001",
    )

    assert other_customer["ticket_id"] != first["ticket_id"]
    assert reopened_request["ticket_id"] != first["ticket_id"]


def test_T6a_ticket_uses_triage_fields_and_preserves_reason_priority_floor(
    tmp_path: Path,
) -> None:
    def triager(message: str) -> dict[str, object]:
        assert "Customer asked" in message
        return {
            "category": "delivery_problem",
            "priority": "low",
            "language": "Roman Urdu",
            "order_id": "QB-1001",
            "summary": "Delivery arrived late.",
            "needs_human": True,
        }

    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite", triage_fn=triager)

    result = desk.create(
        "C-101",
        "safety",
        "Customer asked for help.",
        chat_summary="Customer asked about a late delivery.",
    )

    ticket = desk.get(result["ticket_id"])
    assert ticket["category"] == "delivery_problem"
    assert ticket["priority"] == "urgent"
    assert ticket["language"] == "Roman Urdu"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["summary"] == "Delivery arrived late."
    assert ticket["needs_human"] is True


def test_T6a_default_triage_extracts_language_order_and_human_need(
    tmp_path: Path,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")

    result = desk.create(
        "C-101",
        "asked_for_human",
        "Please help.",
        chat_summary="Mujhe QB-1001 ke order ke bare mein kisi se baat karni hai.",
    )

    ticket = desk.get(result["ticket_id"])
    assert ticket["category"] == "order_status"
    assert ticket["language"] == "Roman Urdu"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["needs_human"] is True
    assert ticket["summary"] == "Mujhe QB-1001 ke order ke bare mein kisi se baat karni hai."


def test_T6b_triage_failure_keeps_reason_defaults_and_still_creates_ticket(
    tmp_path: Path,
) -> None:
    def failing_triager(message: str) -> dict[str, object]:
        raise RuntimeError("triage unavailable")

    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite", triage_fn=failing_triager)

    result = desk.create(
        "C-101",
        "safety",
        "Please help with an unsafe product.",
        category="other",
        priority="normal",
        chat_summary="Please help with an unsafe product.",
    )

    ticket = desk.get(result["ticket_id"])
    assert result["ok"] is True
    assert ticket is not None
    assert ticket["priority"] == "urgent"
    assert ticket["category"] == "other"
    assert ticket["summary"] == "Please help with an unsafe product."
    assert ticket["needs_human"] is False


def test_T6c_triage_priority_cannot_lower_reason_priority(tmp_path: Path) -> None:
    desk = TicketDesk(
        db_path=tmp_path / "tickets.sqlite",
        triage_fn=lambda message: {
            "category": "complaint",
            "priority": "normal",
            "language": "English",
            "order_id": None,
            "summary": "Legal follow-up requested.",
            "needs_human": True,
        },
    )

    result = desk.create("C-101", "legal", "Please follow up.")

    assert result["ok"] is True
    assert desk.get(result["ticket_id"])["priority"] == "high"


def test_R23_triage_and_chat_summary_are_masked_before_persistence(
    tmp_path: Path,
) -> None:
    desk = TicketDesk(
        db_path=tmp_path / "tickets.sqlite",
        triage_fn=lambda message: {
            "category": "other",
            "priority": "normal",
            "language": "English",
            "order_id": None,
            "summary": f"Call 0300-1234567. {message}",
            "needs_human": False,
        },
    )

    result = desk.create(
        "C-101",
        "not_found",
        "Please answer my question.",
        chat_summary="Customer phone is 0300-1234567.",
    )
    ticket = desk.get(result["ticket_id"])
    persisted = str(ticket)

    assert "[PHONE]" in persisted
    assert "0300-1234567" not in persisted


def test_T8a_ineligible_customer_refund_is_refused_without_payment_or_ticket(
    tmp_path: Path,
) -> None:
    from copilot.customer_agent import CustomerContext, build_customer_tools
    from copilot.store import Store
    from types import SimpleNamespace

    store = Store()
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    customers = {"C-101": {"order_ids": ["QB-1004"]}}
    tools = {tool.name: tool for tool in build_customer_tools(store, desk, object(), customers)}
    runtime = SimpleNamespace(context=CustomerContext(customer_id="C-101"))

    result = tools["request_refund"].func(
        order_id="QB-1004",
        sku="H-301",
        reason="damaged",
        runtime=runtime,
    )

    assert result["result"] == "refused"
    assert "Refund window has passed" in result["message"]
    assert store.refunds == []
    assert desk.open_tickets() == []


def test_T8b_eligible_customer_refund_of_one_thousand_is_paid_once(
    tmp_path: Path,
) -> None:
    from copilot.customer_agent import CustomerContext, build_customer_tools
    from copilot.store import Store
    from types import SimpleNamespace

    store = Store()
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    customers = {"C-101": {"order_ids": ["QB-1001"]}}
    tools = {tool.name: tool for tool in build_customer_tools(store, desk, object(), customers)}
    runtime = SimpleNamespace(context=CustomerContext(customer_id="C-101"))

    first = tools["request_refund"].func(
        order_id="QB-1001",
        sku="F-104",
        reason="damaged",
        runtime=runtime,
    )
    second = tools["request_refund"].func(
        order_id="QB-1001",
        sku="F-104",
        reason="damaged",
        runtime=runtime,
    )

    assert first == {"result": "paid", "refund_id": "RF-0001", "amount": 1000}
    assert second["result"] == "refused"
    assert len(store.refunds) == 1
    assert desk.open_tickets() == []


def test_T8c_eligible_customer_refund_over_one_thousand_creates_review_ticket(
    tmp_path: Path,
) -> None:
    from copilot.customer_agent import CustomerContext, build_customer_tools
    from copilot.store import Store
    from types import SimpleNamespace

    store = Store()
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    customers = {"C-101": {"order_ids": ["QB-1001"]}}
    tools = {tool.name: tool for tool in build_customer_tools(store, desk, object(), customers)}
    runtime = SimpleNamespace(context=CustomerContext(customer_id="C-101"))

    result = tools["request_refund"].func(
        order_id="QB-1001",
        sku="G-201",
        reason="damaged",
        runtime=runtime,
    )

    assert result["result"] == "ticket"
    assert result["amount"] == 1900
    assert store.refunds == []
    ticket = desk.get(result["ticket_id"])
    assert ticket["reason"] == "refund_review"
    assert ticket["refund"]["sku"] == "G-201"
    assert ticket["refund"]["amount"] == 1900


def test_T11c_staff_approval_rechecks_store_rules_before_paying(
    tmp_path: Path,
) -> None:
    from copilot.store import Store
    from copilot.tickets import approve_refund_ticket

    store = Store()
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    result = desk.create(
        "C-101",
        "refund_review",
        "Review refund.",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "F-104", "amount": 1000, "refund_reason": "damaged"},
    )

    approved = approve_refund_ticket(desk, store, result["ticket_id"])

    assert approved == {"ok": True, "refund_id": "RF-0001", "amount": 1000}
    assert store.refunds[0]["sku"] == "F-104"
    assert desk.get(result["ticket_id"])["status"] == "resolved"


def test_T11c_staff_approval_refuses_item_that_became_ineligible(
    tmp_path: Path,
) -> None:
    from copilot.store import Store
    from copilot.tickets import approve_refund_ticket

    store = Store()
    prior_refund = store.issue_refund("QB-1001", "F-104", "damaged")
    assert prior_refund["success"] is True
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    ticket = desk.create(
        "C-101",
        "refund_review",
        "Review duplicate refund.",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "F-104", "amount": 1000, "refund_reason": "damaged"},
    )

    result = approve_refund_ticket(desk, store, ticket["ticket_id"])

    assert result["ok"] is False
    assert "already been refunded" in result["error"]
    assert len(store.refunds) == 1
    assert desk.get(ticket["ticket_id"])["status"] == "open"


def test_T11d_staff_rejection_saves_reason_and_resolves_refund_ticket(
    tmp_path: Path,
) -> None:
    from copilot.tickets import reject_refund_ticket

    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    ticket = desk.create(
        "C-101",
        "refund_review",
        "Review refund.",
        category="refund",
        refund={"sku": "F-104", "amount": 1000, "refund_reason": "damaged"},
    )

    result = reject_refund_ticket(desk, ticket["ticket_id"], "Item is outside the policy.")

    assert result == {"ok": True}
    saved = desk.get(ticket["ticket_id"])
    assert saved["status"] == "resolved"
    assert saved["staff_reply"] == "Item is outside the policy."


def test_T13_customer_tools_do_not_expose_staff_refund_or_status_actions() -> None:
    from copilot.customer_agent import CUSTOMER_TOOL_NAMES, build_customer_tools

    tools = build_customer_tools(object(), object(), object(), {})

    assert [tool.name for tool in tools] == CUSTOMER_TOOL_NAMES
    assert not {"approve_refund_ticket", "reject_refund_ticket", "set_status"} & {
        tool.name for tool in tools
    }


def test_T9_chat_reply_includes_ticket_reference_and_reply_time() -> None:
    import json

    from langchain_core.messages import AIMessage, ToolMessage

    from copilot.customer_agent import chat_once

    class TicketAgent:
        def invoke(self, *_: object, **__: object) -> dict[str, object]:
            return {
                "messages": [
                    AIMessage(content="I have sent this to the support team."),
                    ToolMessage(
                        content=json.dumps(
                            {
                                "ok": True,
                                "ticket_id": "T-0001",
                                "status": "open",
                                "existing": False,
                            }
                        ),
                        name="create_ticket",
                        tool_call_id="call-1",
                    ),
                ]
            }

    result = chat_once(TicketAgent(), "C-101", "chat-1", "Please help.")

    assert result["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert "T-0001" in result["reply"]
    assert "open" in result["reply"]
    assert "Our team replies within 24 hours." in result["reply"]


def test_T10_customer_ticket_list_is_scoped_and_excludes_internal_data(
    tmp_path: Path,
) -> None:
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite")
    own = desk.create(
        "C-101",
        "not_found",
        "Help with my order.",
        order_id="QB-1001",
    )
    other = desk.create("C-202", "asked_for_human", "Other customer's request.")
    desk.add_note(own["ticket_id"], "Internal phone 0300-1234567.")
    desk.reply(own["ticket_id"], "We are looking into this.")

    tickets = desk.for_customer("C-101")

    assert tickets == [
        {
            "ticket_id": own["ticket_id"],
            "status": "waiting_on_customer",
            "summary": "Help with my order.",
            "order_id": "QB-1001",
            "staff_reply": "We are looking into this.",
        }
    ]
    assert other["ticket_id"] not in str(tickets)
    assert "internal_note" not in str(tickets)


def test_T10_customer_tool_never_returns_unscoped_ticket_records() -> None:
    from types import SimpleNamespace

    from copilot.customer_agent import CustomerContext, build_customer_tools

    class UnscopedDesk:
        tickets = [{"customer_id": "C-202", "ticket_id": "T-0001"}]

    tools = {
        item.name: item
        for item in build_customer_tools(object(), UnscopedDesk(), object(), {})
    }

    tickets = tools["check_my_tickets"].func(
        runtime=SimpleNamespace(context=CustomerContext(customer_id="C-101")),
    )

    assert tickets == []


def test_T12_ticket_and_refund_events_are_logged_without_pii_or_secrets(
    tmp_path: Path,
) -> None:
    import json
    from types import SimpleNamespace

    from copilot.customer_agent import CustomerContext, build_customer_tools
    from copilot.store import Store

    log_path = tmp_path / "copilot.jsonl"
    desk = TicketDesk(db_path=tmp_path / "tickets.sqlite", log_path=log_path)
    created = desk.create(
        "C-101",
        "asked_for_human",
        "Please call 0300-1234567.",
    )
    desk.set_status(created["ticket_id"], "in_progress")

    store = Store()
    customers = {"C-101": {"order_ids": ["QB-1001"]}}
    tools = {
        item.name: item
        for item in build_customer_tools(
            store,
            desk,
            object(),
            customers,
            log_path=log_path,
        )
    }
    tools["request_refund"].func(
        order_id="QB-1001",
        sku="F-104",
        reason="damaged",
        runtime=SimpleNamespace(context=CustomerContext(customer_id="C-101")),
    )
    tools["request_refund"].func(
        order_id="QB-1001",
        sku="G-201",
        reason="damaged",
        runtime=SimpleNamespace(context=CustomerContext(customer_id="C-101")),
    )

    raw_log = log_path.read_text(encoding="utf-8")
    events = [json.loads(line) for line in raw_log.splitlines()]

    assert {event["event"] for event in events} >= {
        "ticket_created",
        "ticket_updated",
        "escalated",
        "refund_paid",
        "refund_ticket",
    }
    assert all(event.get("customer_id") == "C-101" for event in events)
    assert "0300-1234567" not in raw_log
    assert "reason" in next(event for event in events if event["event"] == "escalated")
    assert "refund_id" in next(event for event in events if event["event"] == "refund_paid")
    assert "amount" in next(event for event in events if event["event"] == "refund_ticket")
