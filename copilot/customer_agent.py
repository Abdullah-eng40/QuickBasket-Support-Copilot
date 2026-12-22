from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


CUSTOMER_TOOL_NAMES = [
    "search_help",
    "get_my_orders",
    "get_order",
    "find_products",
    "check_refund",
    "request_refund",
    "create_ticket",
    "check_my_tickets",
]


@dataclass(frozen=True)
class CustomerContext:
    customer_id: str


def load_customers(path: str | Path = "data/customers.json") -> dict[str, dict[str, Any]]:
    """Load customer records keyed by customer ID."""
    customer_path = Path(path)
    rows = json.loads(customer_path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Customer data must be a JSON list.")

    customers: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        customer_id = str(row.get("customer_id", "")).strip()
        if customer_id:
            customers[customer_id] = dict(row)
    return customers


def check_login(
    customers: dict[str, dict[str, Any]],
    customer_id: str,
    last4: str,
) -> bool:
    """Check an existing customer ID and exactly four phone digits."""
    if re.fullmatch(r"\d{4}", last4) is None:
        return False

    customer = customers.get(customer_id)
    if customer is None:
        return False

    phone = re.sub(r"\D", "", str(customer.get("phone", "")))
    return len(phone) >= 4 and phone[-4:] == last4


def build_customer_agent(
    model: Any,
    store: Any,
    desk: Any,
    search: Any,
    customers: dict[str, dict[str, Any]],
    checkpointer: Any | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
) -> Any:
    """Placeholder until the customer tools and instructions task is implemented."""
    raise NotImplementedError("Customer agent construction is not implemented.")
