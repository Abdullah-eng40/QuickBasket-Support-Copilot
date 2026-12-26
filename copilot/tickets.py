from __future__ import annotations

import json
import os
import re
import sqlite3
import string
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from copilot.logs import log_event
from copilot.safety import mask_pii
from copilot.store import Store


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
_VALID_CATEGORIES = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}
_ORDER_ID_IN_TEXT = re.compile(r"\b#?\s*QB[ -]?\d{4}\b", re.IGNORECASE)
_ROMAN_URDU_WORDS = {
    "aap",
    "apka",
    "apki",
    "bhai",
    "chahiye",
    "hai",
    "hain",
    "kar",
    "karo",
    "kya",
    "mujhe",
    "mera",
    "meri",
    "nahi",
    "please",
    "raha",
    "rider",
}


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


def triage_message(
    message: str,
    triage_fn: Callable[[str], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return a validated ticket triage result, with deterministic local defaults."""
    fallback = _default_triage(message)
    if triage_fn is None:
        return fallback

    try:
        candidate = triage_fn(message)
    except Exception:
        return {**fallback, "_triage_failed": True}

    if not isinstance(candidate, dict):
        return {**fallback, "_triage_failed": True}
    category = candidate.get("category")
    priority = candidate.get("priority")
    language = candidate.get("language")
    summary = candidate.get("summary")
    needs_human = candidate.get("needs_human")
    order_id = candidate.get("order_id")

    return {
        "category": category if isinstance(category, str) and category in _VALID_CATEGORIES else fallback["category"],
        "priority": priority if isinstance(priority, str) and priority in _PRIORITY_RANK else fallback["priority"],
        "language": language if isinstance(language, str) and language in {"English", "Urdu", "Roman Urdu"} else fallback["language"],
        "order_id": order_id if isinstance(order_id, str) and order_id.strip() else fallback["order_id"],
        "summary": summary if isinstance(summary, str) and summary.strip() else fallback["summary"],
        "needs_human": needs_human if isinstance(needs_human, bool) else fallback["needs_human"],
        "_triage_failed": False,
    }


def _default_triage(message: str) -> dict[str, Any]:
    normalized = message.casefold()
    handover_reason = detect_handover(message)
    if any(term in normalized for term in ("refund", "money back", "return")):
        category = "refund"
    elif any(term in normalized for term in ("deliver", "rider", "late", "arrived", "missing order")):
        category = "delivery_problem"
    elif any(term in normalized for term in ("product", "item", "sku", "available")):
        category = "product_question"
    elif any(term in normalized for term in ("complaint", "unhappy", "terrible", "bad service")):
        category = "complaint"
    elif any(term in normalized for term in ("order", "status", "where is")):
        category = "order_status"
    else:
        category = "other"

    if any("\u0600" <= character <= "\u06ff" for character in message):
        language = "Urdu"
    else:
        words = set(re.findall(r"[a-z]+", normalized))
        language = "Roman Urdu" if words & _ROMAN_URDU_WORDS else "English"

    priority = {
        "safety": "urgent",
        "legal": "high",
        "asked_for_human": "normal",
    }.get(handover_reason, "normal")
    order_match = _ORDER_ID_IN_TEXT.search(message)
    extracted_order_id = None
    if order_match is not None:
        extracted_order_id = re.sub(r"[\s#]", "", order_match.group(0)).upper()
        extracted_order_id = re.sub(r"^QB(?=\d)", "QB-", extracted_order_id)

    summary = " ".join(message.split())
    summary = summary.strip(string.whitespace)
    if len(summary) > 200:
        summary = summary[:197].rstrip() + "..."
    return {
        "category": category,
        "priority": priority,
        "language": language,
        "order_id": extracted_order_id,
        "summary": summary or "Customer requested support.",
        "needs_human": handover_reason is not None,
        "_triage_failed": False,
    }


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class TicketDesk:
    """SQLite-backed ticket repository for customer and staff workflows."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        triage_fn: Callable[[str], dict[str, Any]] | None = None,
        log_path: str | Path | None = None,
    ) -> None:
        self._triage_fn = triage_fn
        self._log_path = (
            log_path
            if log_path is not None
            else os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl")
        )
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
        if category not in _VALID_CATEGORIES:
            return {"ok": False, "error": "Unknown ticket category."}

        if priority is not None and priority not in _PRIORITY_RANK:
            return {"ok": False, "error": "Unknown ticket priority."}
        triage_input = str(chat_summary or summary)
        try:
            triage = triage_message(triage_input, self._triage_fn)
        except Exception:
            triage = {**_default_triage(triage_input), "_triage_failed": True}
        triage_failed = bool(triage.get("_triage_failed"))
        if triage_failed:
            triage = {
                "category": category,
                "priority": REASONS[reason],
                "language": "English",
                "order_id": order_id,
                "summary": summary,
                "needs_human": False,
            }
        triage_category = triage.get("category")
        selected_category = triage_category if triage_category in _VALID_CATEGORIES else category

        priorities = [REASONS[reason], triage.get("priority", "normal")]
        if priority is not None:
            priorities.append(priority)
        selected_priority = max(priorities, key=lambda value: _PRIORITY_RANK.get(value, 0))

        triaged_summary = triage.get("summary")
        selected_summary = triaged_summary if isinstance(triaged_summary, str) and triaged_summary.strip() else summary
        safe_summary = mask_pii(" ".join(selected_summary.split()))[:200]
        safe_chat_summary = mask_pii(str(chat_summary))[:500]
        triaged_order = triage.get("order_id")
        selected_order = order_id if order_id is not None else triaged_order
        normalized_order_id = selected_order.strip() if isinstance(selected_order, str) and selected_order.strip() else None
        safe_refund = dict(refund) if refund is not None else None
        created_at = _timestamp()

        existing = self._find_duplicate(customer_id, reason, normalized_order_id)
        if existing is not None:
            note = mask_pii(safe_summary)[:500]
            prior_note = str(existing.get("internal_note") or "")
            existing["internal_note"] = "\n".join(part for part in (prior_note, note) if part)[:1000]
            existing["updated_at"] = created_at
            self._save(existing)
            self._log("ticket_updated", existing, status=existing["status"])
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
            "category": selected_category,
            "priority": selected_priority,
            "status": "open",
            "reason": reason,
            "summary": safe_summary,
            "chat_summary": safe_chat_summary,
            "language": str(triage.get("language", "English")),
            "needs_human": bool(triage.get("needs_human", False)),
            "created_at": created_at,
            "updated_at": created_at,
            "staff_reply": None,
            "internal_note": "",
        }
        if safe_refund is not None:
            ticket["refund"] = safe_refund
        self._save(ticket)
        self._log(
            "ticket_created",
            ticket,
            reason=reason,
            priority=selected_priority,
        )
        self._log("escalated", ticket, reason=reason)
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

    def _log(self, event: str, ticket: dict[str, Any], **fields: Any) -> None:
        log_event(
            event,
            f"ticket:{ticket['ticket_id']}",
            customer_id=ticket["customer_id"],
            **fields,
            log_path=self._log_path,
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
        self._log("ticket_updated", ticket, status=status)
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save a masked staff reply and move the ticket to waiting on the customer."""
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        if not isinstance(text, str) or not text.strip():
            return {"ok": False, "error": "Staff reply cannot be empty."}
        if "waiting_on_customer" not in MOVES[ticket["status"]]:
            return {
                "ok": False,
                "error": f"Cannot reply to a ticket in {ticket['status']} status.",
            }
        ticket["staff_reply"] = mask_pii(text.strip())[:500]
        ticket["status"] = "waiting_on_customer"
        ticket["updated_at"] = _timestamp()
        self._save(ticket)
        self._log("ticket_updated", ticket, status=ticket["status"])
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
        self._log("ticket_updated", ticket, status=ticket["status"])
        return {"ok": True}

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return only the customer-visible fields for that customer's tickets."""
        rows = self._database.execute(
            "SELECT payload FROM tickets WHERE customer_id = ? ORDER BY rowid",
            (customer_id,),
        ).fetchall()
        visible_fields = ("ticket_id", "status", "summary", "order_id", "staff_reply")
        return [
            {field: ticket.get(field) for field in visible_fields}
            for ticket in (json.loads(row["payload"]) for row in rows)
        ]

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


def approve_refund_ticket(
    desk: TicketDesk,
    store: Store,
    ticket_id: str,
) -> dict[str, Any]:
    """Recheck Store refund eligibility before paying and resolving a ticket."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Ticket not found."}
    if ticket.get("reason") != "refund_review" or not isinstance(ticket.get("refund"), dict):
        return {"ok": False, "error": "Ticket is not a refund review."}
    status = ticket.get("status")
    if "resolved" not in MOVES.get(status, set()):
        return {"ok": False, "error": f"Cannot approve a refund ticket in {status} status."}

    refund_details = ticket["refund"]
    order_id = ticket.get("order_id")
    sku = refund_details.get("sku")
    reason = refund_details.get("refund_reason")
    if not all(isinstance(value, str) and value for value in (order_id, sku, reason)):
        return {"ok": False, "error": "Refund ticket is missing required order, SKU, or reason details."}

    result = store.issue_refund(order_id, sku, reason)
    if not result.get("success"):
        refusal = result.get("reason")
        return {
            "ok": False,
            "error": str(refusal or "Refund is no longer eligible."),
        }

    desk.set_status(ticket_id, "resolved")
    desk._log(
        "refund_paid",
        ticket,
        refund_id=result["refund_id"],
        amount=result["amount"],
    )
    return {
        "ok": True,
        "refund_id": result["refund_id"],
        "amount": result["amount"],
    }


def reject_refund_ticket(
    desk: TicketDesk,
    ticket_id: str,
    reason: str,
) -> dict[str, Any]:
    """Save a staff rejection reason and resolve the refund ticket."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Ticket not found."}
    if ticket.get("reason") != "refund_review" or not isinstance(ticket.get("refund"), dict):
        return {"ok": False, "error": "Ticket is not a refund review."}
    if not isinstance(reason, str) or not reason.strip():
        return {"ok": False, "error": "A rejection reason is required."}
    status = ticket.get("status")
    if "resolved" not in MOVES.get(status, set()):
        return {"ok": False, "error": f"Cannot reject a refund ticket in {status} status."}

    ticket["staff_reply"] = mask_pii(reason.strip())[:500]
    ticket["status"] = "resolved"
    ticket["updated_at"] = _timestamp()
    desk._save(ticket)
    desk._log("ticket_updated", ticket, status=ticket["status"])
    return {"ok": True}
