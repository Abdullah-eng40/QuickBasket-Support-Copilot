from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from typing import Any

from copilot.store import Store
from copilot.tickets import (
    STATUSES,
    TicketDesk,
    approve_refund_ticket,
    reject_refund_ticket,
)


def _print_result(result: dict[str, Any]) -> None:
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not result.get("ok"):
        raise SystemExit(1)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="copilot staff")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("tickets", help="list open tickets")
    ticket_parser = commands.add_parser("ticket", help="show a ticket's full details")
    ticket_parser.add_argument("ticket_id")
    reply_parser = commands.add_parser("reply", help="reply to a ticket")
    reply_parser.add_argument("ticket_id")
    reply_parser.add_argument("text")
    status_parser = commands.add_parser("status", help="change a ticket's status")
    status_parser.add_argument("ticket_id")
    status_parser.add_argument("status", choices=STATUSES)
    approve_parser = commands.add_parser("approve", help="approve a refund ticket")
    approve_parser.add_argument("ticket_id")
    reject_parser = commands.add_parser("reject", help="reject a refund ticket")
    reject_parser.add_argument("ticket_id")
    reject_parser.add_argument("reason")
    args = parser.parse_args(argv)

    db_path = os.getenv("DB_PATH", "db/quickbasket.db")
    log_path = os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl")
    desk = TicketDesk(db_path=db_path, log_path=log_path)

    if args.command == "tickets":
        print(json.dumps(desk.open_tickets(), indent=2, ensure_ascii=False))
        return

    if args.command == "ticket":
        ticket = desk.get(args.ticket_id)
        if ticket is None:
            _print_result({"ok": False, "error": "Ticket not found."})
        print(json.dumps(ticket, indent=2, ensure_ascii=False))
        return

    if args.command == "reply":
        result = desk.reply(args.ticket_id, args.text)
        if result.get("ok"):
            result.update({"ticket_id": args.ticket_id, "status": "waiting_on_customer"})
    elif args.command == "status":
        result = desk.set_status(args.ticket_id, args.status)
        if result.get("ok"):
            result.update({"ticket_id": args.ticket_id, "status": args.status})
    elif args.command == "approve":
        result = approve_refund_ticket(desk, Store(db_path=db_path), args.ticket_id)
    else:
        result = reject_refund_ticket(desk, args.ticket_id, args.reason)

    _print_result(result)
