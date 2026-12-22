import json
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii


_ORDER_ID_PATTERN = re.compile(r"#?\s*QB[ -]?(\d{4})", re.IGNORECASE)


def normalize_order_id(order_id: str) -> str | None:
    """Return a canonical order ID, or None when the whole input is invalid."""
    match = _ORDER_ID_PATTERN.fullmatch(order_id.strip())
    if match is None:
        return None
    return f"QB-{match.group(1)}"


class Store:
    """Read made-up store fixtures and maintain per-instance store state."""

    def __init__(
        self,
        data_dir: str | Path | None = None,
        db_path: str | Path | None = None,
    ) -> None:
        fixture_dir = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parent.parent / "data"
        orders_path = fixture_dir / "orders.json"
        products_path = fixture_dir / "products.json"
        self._orders: list[dict[str, Any]] = json.loads(orders_path.read_text(encoding="utf-8"))
        self._products: list[dict[str, Any]] = json.loads(products_path.read_text(encoding="utf-8"))
        self.tickets: list[dict[str, Any]] = []
        self.refunds: list[dict[str, Any]] = []
        self._refunded_lines: set[tuple[str, str]] = set()
        self._database: sqlite3.Connection | None = None

        if db_path is not None:
            database_path = str(db_path)
            if database_path != ":memory:":
                Path(database_path).parent.mkdir(parents=True, exist_ok=True)
            self._database = sqlite3.connect(database_path)
            self._initialize_database()
            self._load_persisted_state()

    def _initialize_database(self) -> None:
        if self._database is None:
            return
        self._database.executescript(
            """
            CREATE TABLE IF NOT EXISTS store_refunds (
                refund_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                sku TEXT NOT NULL,
                payload TEXT NOT NULL,
                UNIQUE (order_id, sku)
            );
            CREATE TABLE IF NOT EXISTS store_tickets (
                ticket_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            );
            """
        )
        self._database.commit()

    def _load_persisted_state(self) -> None:
        if self._database is None:
            return
        refund_rows = self._database.execute(
            "SELECT payload FROM store_refunds ORDER BY rowid"
        ).fetchall()
        self.refunds = [json.loads(payload) for (payload,) in refund_rows]
        self._refunded_lines = {
            (str(refund["order_id"]), str(refund["sku"]).casefold())
            for refund in self.refunds
        }

        ticket_rows = self._database.execute(
            "SELECT payload FROM store_tickets ORDER BY rowid"
        ).fetchall()
        self.tickets = [json.loads(payload) for (payload,) in ticket_rows]

    def _persist_refund(self, refund: dict[str, Any]) -> None:
        if self._database is None:
            return
        with self._database:
            self._database.execute(
                """
                INSERT INTO store_refunds (refund_id, order_id, sku, payload)
                VALUES (?, ?, ?, ?)
                """,
                (
                    refund["refund_id"],
                    refund["order_id"],
                    refund["sku"],
                    json.dumps(refund, ensure_ascii=False),
                ),
            )

    def _persist_ticket(self, ticket: dict[str, Any]) -> None:
        if self._database is None:
            return
        with self._database:
            self._database.execute(
                "INSERT INTO store_tickets (ticket_id, payload) VALUES (?, ?)",
                (ticket["ticket_id"], json.dumps(ticket, ensure_ascii=False)),
            )

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order and mask customer phone data before returning it."""
        normalized_id = normalize_order_id(order_id)
        if normalized_id is None:
            return None

        for order in self._orders:
            if order.get("id") == normalized_id:
                safe_order = dict(order)
                safe_order["phone"] = self._mask_phone(str(order.get("phone", "")))
                safe_order["delivery_note"] = mask_pii(str(order.get("delivery_note", "")))
                safe_order["items"] = [dict(item) for item in order.get("items", [])]
                return safe_order
        return None

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to five products by a case-insensitive name or SKU fragment."""
        normalized_query = query.strip().casefold()
        if not normalized_query:
            return []

        matches = [
            dict(product)
            for product in self._products
            if normalized_query in str(product.get("name", "")).casefold()
            or normalized_query in str(product.get("sku", "")).casefold()
        ]
        return matches[:5]

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check delivery, line, reason, time limit, and prior refund rules."""
        normalized_id = normalize_order_id(order_id)
        order = next((item for item in self._orders if item.get("id") == normalized_id), None)
        if order is None or order.get("status", "").casefold() != "delivered":
            return self._refund_refusal("Order is not delivered or does not exist.")

        normalized_sku = sku.strip().casefold()
        line = next(
            (item for item in order.get("items", []) if str(item.get("sku", "")).casefold() == normalized_sku),
            None,
        )
        if line is None:
            return self._refund_refusal("SKU is not in this order.")

        normalized_reason = re.sub(r"[\s-]+", "_", reason.strip().casefold())
        category = str(line.get("category", "")).casefold()
        allowed_reasons = {
            "fresh": {"damaged", "wrong_item", "missing", "expired"},
            "grocery": {"damaged", "wrong_item", "missing", "expired", "changed_mind"},
            "household": {"damaged", "wrong_item", "missing", "changed_mind"},
            "electronics": {"damaged", "wrong_item", "missing", "not_working"},
        }
        if normalized_reason not in allowed_reasons.get(category, set()):
            return self._refund_refusal("Reason is not eligible for this product category.")

        line_key = (str(order["id"]), str(line["sku"]).casefold())
        if line_key in self._refunded_lines:
            return self._refund_refusal("This order line has already been refunded.")

        delivered_value = order.get("delivered_date")
        if not delivered_value:
            return self._refund_refusal("Delivery date is unavailable.")
        delivered_date = date.fromisoformat(str(delivered_value))
        days_since_delivery = (store_today() - delivered_date).days
        max_days = 1 if category == "fresh" else 7
        if days_since_delivery > max_days:
            return self._refund_refusal("Refund window has passed.")

        amount = int(line["quantity"]) * int(line["price"])
        return {"eligible": True, "amount": amount, "reason": "Eligible for refund."}

    @staticmethod
    def _refund_refusal(reason: str) -> dict[str, Any]:
        return {"eligible": False, "amount": 0, "reason": reason}

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Recheck eligibility and record a refund only when every rule passes."""
        check = self.check_refund(order_id, sku, reason)
        if not check["eligible"]:
            return {"success": False, "refund_id": None, "reason": check["reason"]}

        normalized_id = normalize_order_id(order_id)
        if normalized_id is None:
            return {"success": False, "refund_id": None, "reason": "Invalid order ID."}

        order = next(item for item in self._orders if item.get("id") == normalized_id)
        normalized_sku = sku.strip().casefold()
        line = next(
            item for item in order.get("items", [])
            if str(item.get("sku", "")).casefold() == normalized_sku
        )
        refund_id = f"RF-{len(self.refunds) + 1:04d}"
        refund = {
            "refund_id": refund_id,
            "order_id": normalized_id,
            "sku": str(line["sku"]),
            "amount": check["amount"],
            "reason": reason,
        }
        self._persist_refund(refund)
        self.refunds.append(refund)
        self._refunded_lines.add((normalized_id, normalized_sku))
        return {"success": True, **refund}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a numbered support ticket after validating all supplied fields."""
        categories = {
            "order_status",
            "refund",
            "delivery_problem",
            "product_question",
            "complaint",
            "other",
        }
        priorities = {"low", "normal", "high", "urgent"}
        if not 1 <= len(summary) <= 200:
            return {"success": False, "ticket_id": None, "reason": "Summary must be 1 to 200 characters."}
        if category not in categories:
            return {"success": False, "ticket_id": None, "reason": "Unknown ticket category."}
        if priority not in priorities:
            return {"success": False, "ticket_id": None, "reason": "Unknown ticket priority."}

        normalized_id: str | None = None
        if order_id is not None:
            normalized_id = normalize_order_id(order_id)
            if normalized_id is None or not any(
                order.get("id") == normalized_id for order in self._orders
            ):
                return {"success": False, "ticket_id": None, "reason": "Order does not exist."}

        ticket_id = f"T-{len(self.tickets) + 1:04d}"
        ticket = {
            "ticket_id": ticket_id,
            "summary": summary,
            "category": category,
            "priority": priority,
            "order_id": normalized_id,
        }
        self._persist_ticket(ticket)
        self.tickets.append(ticket)
        return {"success": True, **ticket}

    @staticmethod
    def _mask_phone(phone: str) -> str:
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 6:
            return "[PHONE]"
        return f"{digits[:4]}-*****{digits[-2:]}"
