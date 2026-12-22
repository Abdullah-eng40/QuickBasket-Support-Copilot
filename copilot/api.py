from __future__ import annotations

import os
import secrets
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot.customer_agent import (
    build_customer_agent,
    chat_once,
    check_login,
    load_customers,
)
from copilot.logs import log_event


class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


def create_app(
    model: Any | None = None,
    store: Any | None = None,
    desk: Any | None = None,
    search: Any | None = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
) -> FastAPI:
    """Create the authenticated customer FastAPI application."""
    app = FastAPI(title="QuickBasket Customer Support")

    origin = frontend_origin or os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if customers is None:
        customers = load_customers()

    if store is None:
        from copilot.store import Store

        store = Store()
    if search is None:
        from copilot.knowledge import HelpSearch

        search = HelpSearch()
    if desk is None:
        desk = _InMemoryDesk()
    if model is None:
        from copilot.config import get_model

        model = get_model()

    try:
        agent = build_customer_agent(
            model,
            store,
            desk,
            search,
            customers,
            log_path=log_path,
        )
    except Exception:
        agent = None

    sessions: dict[str, str] = {}

    def _log(event: str, customer_id: str, level: str = "INFO", **fields: Any) -> None:
        log_event(
            event,
            customer_id,
            level=level,
            log_path=log_path,
            customer_id=customer_id,
            **fields,
        )

    def _customer_from_authorization(authorization: str | None) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Not authenticated.")
        token = authorization[7:].strip()
        customer_id = sessions.get(token)
        if customer_id is None:
            raise HTTPException(status_code=401, detail="Not authenticated.")
        return customer_id

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/login")
    def login(request: LoginRequest) -> dict[str, str]:
        if not check_login(customers or {}, request.customer_id, request.last4):
            _log("login", request.customer_id, "WARNING", ok=False)
            raise HTTPException(status_code=401, detail="Wrong customer ID or digits.")
        customer = (customers or {})[request.customer_id]
        token = secrets.token_urlsafe(32)
        sessions[token] = request.customer_id
        _log("login", request.customer_id, ok=True)
        return {
            "token": token,
            "customer_id": request.customer_id,
            "name": str(customer.get("name", "")),
        }

    @app.post("/api/logout")
    def logout(authorization: str | None = Header(default=None)) -> dict[str, bool]:
        customer_id = _customer_from_authorization(authorization)
        token = authorization[7:].strip()
        sessions.pop(token, None)
        _log("logout", customer_id, ok=True)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(
        request: ChatRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        customer_id = _customer_from_authorization(authorization)
        if agent is None:
            response = {
                "chat_id": request.chat_id,
                "reply": "Sorry, I could not complete that request. Please let me create a support ticket for our team.",
                "sources": [],
                "ticket": None,
            }
        else:
            response = chat_once(agent, customer_id, request.chat_id, request.message)
        _log("message_in", customer_id, message=request.message)
        _log("message_out", customer_id, message=response["reply"])
        return {
            "chat_id": request.chat_id,
            "reply": response["reply"],
            "sources": response["sources"],
            "ticket": response["ticket"],
        }

    @app.get("/api/tickets")
    def tickets(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        customer_id = _customer_from_authorization(authorization)
        if hasattr(desk, "for_customer"):
            return {"tickets": desk.for_customer(customer_id)}
        return {"tickets": []}

    app.state.sessions = sessions
    app.state.customer_agent = agent
    return app


class _InMemoryDesk:
    """Small desk fallback for applications without a Feature 6 TicketDesk."""

    def __init__(self) -> None:
        self._tickets: dict[str, list[dict[str, Any]]] = {}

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
        ticket_id = f"T-{len(self._tickets.get(customer_id, [])) + 1:04d}"
        ticket = {
            "ticket_id": ticket_id,
            "status": "open",
            "reason": reason,
            "summary": summary,
            "order_id": order_id,
        }
        self._tickets.setdefault(customer_id, []).append(ticket)
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return [
            {
                "ticket_id": ticket["ticket_id"],
                "status": ticket["status"],
                "summary": ticket["summary"],
                "order_id": ticket["order_id"],
                "staff_reply": None,
            }
            for ticket in self._tickets.get(customer_id, [])
        ]
