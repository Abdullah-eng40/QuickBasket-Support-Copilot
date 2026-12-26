from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from copilot.tickets import TicketDesk


def test_T11a_staff_cli_lists_open_tickets_in_priority_order(
    tmp_path: Path,
    monkeypatch: Any,
    capsys: Any,
) -> None:
    from copilot.cli import main

    database_path = tmp_path / "tickets.sqlite"
    desk = TicketDesk(db_path=database_path, log_path=tmp_path / "events.jsonl")
    desk.create("C-101", "not_found", "Normal request.")
    desk.create("C-101", "safety", "Urgent request.")
    monkeypatch.setenv("DB_PATH", str(database_path))

    main(["staff", "tickets"])

    output = capsys.readouterr().out
    assert output.index("Urgent request.") < output.index("Normal request.")


def test_T11b_staff_cli_opens_replies_and_changes_ticket_status(
    tmp_path: Path,
    monkeypatch: Any,
    capsys: Any,
) -> None:
    from copilot.cli import main

    database_path = tmp_path / "tickets.sqlite"
    desk = TicketDesk(db_path=database_path, log_path=tmp_path / "events.jsonl")
    created = desk.create("C-101", "not_found", "Help with delivery.")
    ticket_id = created["ticket_id"]
    monkeypatch.setenv("DB_PATH", str(database_path))

    main(["staff", "ticket", ticket_id])
    assert "Help with delivery." in capsys.readouterr().out

    main(["staff", "reply", ticket_id, "We are checking this."])
    assert "waiting_on_customer" in capsys.readouterr().out
    assert desk.get(ticket_id)["staff_reply"] == "We are checking this."

    main(["staff", "status", ticket_id, "resolved"])
    assert "resolved" in capsys.readouterr().out
    assert desk.get(ticket_id)["status"] == "resolved"


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_T11cd_staff_cli_processes_refund_decisions(
    tmp_path: Path,
    monkeypatch: Any,
    capsys: Any,
    decision: str,
) -> None:
    from copilot.cli import main

    database_path = tmp_path / "tickets.sqlite"
    desk = TicketDesk(db_path=database_path, log_path=tmp_path / "events.jsonl")
    created = desk.create(
        "C-101",
        "refund_review",
        "Review requested refund.",
        category="refund",
        order_id="QB-1001",
        refund={"sku": "F-104", "amount": 1000, "refund_reason": "damaged"},
    )
    monkeypatch.setenv("DB_PATH", str(database_path))

    command = ["staff", decision, created["ticket_id"]]
    if decision == "reject":
        command.append("Outside the refund policy.")
    main(command)

    output = json.loads(capsys.readouterr().out)
    assert output["ok"] is True
    assert desk.get(created["ticket_id"])["status"] == "resolved"
    if decision == "approve":
        assert output["refund_id"] == "RF-0001"
    else:
        assert desk.get(created["ticket_id"])["staff_reply"] == "Outside the refund policy."
