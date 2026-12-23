from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii


REASONS = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES = ("open", "in_progress", "waiting_on_customer", "resolved", "closed")
MOVES = {
    "open": {"in_progress", "waiting_on_customer", "resolved"},
    "in_progress": {"waiting_on_customer", "resolved"},
    "waiting_on_customer": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}

_PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
_SAFETY_TERMS = (
    "allergic reaction",
    "allergy",
    "burning",
    "contaminated",
    "electric shock",
    "fire",
    "food poisoning",
    "hurt",
    "injured",
    "injury",
    "safety",
    "smoke",
    "sparks",
    "unsafe",
)
_LEGAL_TERMS = (
    "consumer protection",
    "court",
    "lawyer",
    "legal",
    "lawsuit",
    "police",
    "public complaint",
    "social media",
    "sue",
)
_HUMAN_PHRASES = (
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
)


def _contains_term(text: str, terms: tuple[str, ...]) -> bool:
    normalized = re.sub(r"\s+", " ", text.casefold()).strip()
    return any(
        re.search(rf"(?<!\w){re.escape(term)}(?!\w)", normalized) is not None
        for term in terms
    )


def detect_handover(text: str) -> str | None:
    """Classify a request for urgent safety, legal, or human follow-up."""
    if _contains_term(text, _SAFETY_TERMS):
        return "safety"
    if _contains_term(text, _LEGAL_TERMS):
        return "legal"
    if _contains_term(text, _HUMAN_PHRASES):
        return "asked_for_human"
    return None


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class TicketDesk:
    """SQLite-backed ticket repository for customer and staff workflows."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        selected_path = str(db_path)
        if selected_path != ":memory:":
            Path(selected_path).parent.mkdir(parents=True, exist_ok=True)
        self._database = sqlite3.connect(selected_path)
        self._database.row_factory = sqlite3.Row
        self._database.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,
                order_id TEXT,
                payload TEXT NOT NULL
            )
            """
        )
        self._database.commit()

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a ticket, or append a note to an equivalent open ticket."""
        if reason not in REASONS:
            return {"ok": False, "error": "Unknown ticket reason."}
        if not isinstance(summary, str) or not 1 <= len(summary) <= 200:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        if category not in {"order_status", "refund", "delivery_problem", "product_question", "complaint", "other"}:
            return {"ok": False, "error": "Unknown ticket category."}

        selected_priority = priority or REASONS[reason]
        if selected_priority not in _PRIORITY_RANK:
            return {"ok": False, "error": "Unknown ticket priority."}
        if _PRIORITY_RANK[selected_priority] < _PRIORITY_RANK[REASONS[reason]]:
            selected_priority = REASONS[reason]

        safe_summary = mask_pii(summary)
        safe_chat_summary = mask_pii(str(chat_summary))[:500]
        normalized_order_id = order_id.strip() if isinstance(order_id, str) and order_id.strip() else None
        safe_refund = dict(refund) if refund is not None else None
        created_at = _timestamp()

        existing = self._find_duplicate(customer_id, reason, normalized_order_id)
        if existing is not None:
            note = mask_pii(safe_summary)[:500]
            prior_note = str(existing.get("internal_note") or "")
            existing["internal_note"] = "\n".join(part for part in (prior_note, note) if part)[:1000]
            existing["updated_at"] = created_at
            self._save(existing)
            return {
                "ok": True,
                "ticket_id": existing["ticket_id"],
                "status": existing["status"],
                "existing": True,
            }

        ticket_id = self._next_ticket_id()
        ticket: dict[str, Any] = {
            "ticket_id": ticket_id,
            "customer_id": customer_id,
            "order_id": normalized_order_id,
            "category": category,
            "priority": selected_priority,
            "status": "open",
            "reason": reason,
            "summary": safe_summary,
            "chat_summary": safe_chat_summary,
            "created_at": created_at,
            "updated_at": created_at,
            "staff_reply": None,
            "internal_note": "",
        }
        if safe_refund is not None:
            ticket["refund"] = safe_refund
        self._save(ticket)
        return {
            "ok": True,
            "ticket_id": ticket_id,
            "status": "open",
            "existing": False,
        }

    def _find_duplicate(
        self,
        customer_id: str,
        reason: str,
        order_id: str | None,
    ) -> dict[str, Any] | None:
        if order_id is not None:
            rows = self._database.execute(
                """
                SELECT payload FROM tickets
                WHERE customer_id = ? AND order_id = ? AND status IN (?, ?, ?)
                ORDER BY rowid
                """,
                (customer_id, order_id, "open", "in_progress", "waiting_on_customer"),
            ).fetchall()
        else:
            rows = self._database.execute(
                """
                SELECT payload FROM tickets
                WHERE customer_id = ? AND reason = ? AND order_id IS NULL
                    AND status IN (?, ?, ?)
                ORDER BY rowid
                """,
                (
                    customer_id,
                    reason,
                    "open",
                    "in_progress",
                    "waiting_on_customer",
                ),
            ).fetchall()
        return json.loads(rows[0]["payload"]) if rows else None

    def _next_ticket_id(self) -> str:
        rows = self._database.execute("SELECT ticket_id FROM tickets").fetchall()
        largest = max(
            (int(row["ticket_id"].removeprefix("T-")) for row in rows),
            default=0,
        )
        return f"T-{largest + 1:04d}"

    def _save(self, ticket: dict[str, Any]) -> None:
        with self._database:
            self._database.execute(
                """
                INSERT INTO tickets (ticket_id, customer_id, status, reason, order_id, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticket_id) DO UPDATE SET
                    customer_id = excluded.customer_id,
                    status = excluded.status,
                    reason = excluded.reason,
                    order_id = excluded.order_id,
                    payload = excluded.payload
                """,
                (
                    ticket["ticket_id"],
                    ticket["customer_id"],
                    ticket["status"],
                    ticket["reason"],
                    ticket.get("order_id"),
                    json.dumps(ticket, ensure_ascii=False),
                ),
            )

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        row = self._database.execute(
            "SELECT payload FROM tickets WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
        return json.loads(row["payload"]) if row else None

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        if status not in STATUSES:
            return {"ok": False, "error": "Unknown ticket status."}
        if status not in MOVES[ticket["status"]]:
            return {
                "ok": False,
                "error": f"Cannot move ticket from {ticket['status']} to {status}.",
            }
        ticket["status"] = status
        ticket["updated_at"] = _timestamp()
        self._save(ticket)
        return {"ok": True}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        note = mask_pii(text)[:500]
        prior_note = str(ticket.get("internal_note") or "")
        ticket["internal_note"] = "\n".join(part for part in (prior_note, note) if part)[:1000]
        ticket["updated_at"] = _timestamp()
        self._save(ticket)
        return {"ok": True}

    def open_tickets(self) -> list[dict[str, Any]]:
        rows = self._database.execute(
            "SELECT payload FROM tickets WHERE status NOT IN (?, ?)",
            ("resolved", "closed"),
        ).fetchall()
        priority_order = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
        tickets = [json.loads(row["payload"]) for row in rows]
        return sorted(
            tickets,
            key=lambda ticket: (
                priority_order.get(ticket.get("priority", "normal"), 2),
                ticket.get("created_at", ""),
            ),
        )
