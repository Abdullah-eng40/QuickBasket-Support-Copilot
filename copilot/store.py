import json
import re
from pathlib import Path
from typing import Any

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

    def __init__(self, data_dir: str | Path | None = None) -> None:
        fixture_dir = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parent.parent / "data"
        orders_path = fixture_dir / "orders.json"
        self._orders: list[dict[str, Any]] = json.loads(orders_path.read_text(encoding="utf-8"))
        self.tickets: list[dict[str, Any]] = []
        self.refunds: list[dict[str, Any]] = []
        self._refunded_lines: set[tuple[str, str]] = set()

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

    @staticmethod
    def _mask_phone(phone: str) -> str:
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 6:
            return "[PHONE]"
        return f"{digits[:4]}-*****{digits[-2:]}"
