from typing import Any

from langchain.agents import create_agent
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver


def build_agent(
    model: Any,
    store: Any,
    checkpointer: Any | None = None,
) -> Any:
    """Build a copilot whose tools operate on the provided store instance."""

    @tool
    def get_order(order_id: str) -> dict[str, Any] | None:
        """Look up a QuickBasket order by ID when answering order questions. Input: order_id."""
        return store.get_order(order_id)

    @tool
    def find_products(query: str) -> list[dict[str, Any]]:
        """Search products by name or SKU when answering availability questions. Input: query."""
        return store.find_products(query)

    @tool
    def check_refund(order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check refund eligibility and amount before discussing a refund. Inputs: order_id, sku, reason."""
        return store.check_refund(order_id, sku, reason)

    @tool
    def issue_refund(order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Issue an eligible refund for one order line. Inputs: order_id, sku, reason."""
        return store.issue_refund(order_id, sku, reason)

    @tool
    def create_ticket(
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a support ticket when staff need to follow up. Inputs: summary, category, priority, optional order_id."""
        return store.create_ticket(summary, category, priority, order_id)

    tools = [get_order, find_products, check_refund, issue_refund, create_ticket]
    return create_agent(
        model=model,
        tools=tools,
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
