from __future__ import annotations

import os
import secrets
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot.customer_agent import build_customer_agent, chat_once, check_login
from copilot.logs import log_event


_WRONG_LOGIN_DETAIL = "Wrong customer ID or digits."
_RATE_LIMIT_WINDOW_SECONDS = 600.0
_MAX_MESSAGES_PER_WINDOW = 20
_MAX_WRONG_LOGINS_PER_WINDOW = 5
_LOCKOUT_SECONDS = 600.0


class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization[len("Bearer ") :].strip()
    return token or None


def create_app(
    model: Any,
    store: Any,
    desk: Any,
    search: Any,
    customers: dict[str, dict[str, Any]],
    frontend_origin: str = "http://localhost:5173",
    log_path: str | Path = "logs/copilot.jsonl",
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    """Create the customer-facing FastAPI application."""
    app = FastAPI(title="QuickBasket Customer Support API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    sessions: dict[str, str] = {}
    message_times: dict[str, list[float]] = defaultdict(list)
    failed_logins: dict[str, list[float]] = defaultdict(list)
    locked_until: dict[str, float] = {}
    agent_holder: dict[str, Any] = {}
    desk_holder: dict[str, Any] = {}

    def _get_desk() -> Any:
        if "desk" not in desk_holder:
            desk_holder["desk"] = desk() if callable(desk) else desk
        return desk_holder["desk"]

    def _get_agent() -> Any:
        if "agent" not in agent_holder:
            resolved_model = model() if callable(model) else model
            resolved_store = store() if callable(store) else store
            resolved_desk = _get_desk()
            resolved_search = search() if callable(search) else search
            agent_holder["agent"] = build_customer_agent(
                model=resolved_model,
                store=resolved_store,
                desk=resolved_desk,
                search=resolved_search,
                customers=customers,
                log_path=log_path,
            )
        return agent_holder["agent"]

    def _prune(timestamps: list[float], now: float, window: float) -> list[float]:
        cutoff = now - window
        return [ts for ts in timestamps if ts > cutoff]

    def _require_customer(authorization: str | None = Header(default=None)) -> tuple[str, str]:
        token = _extract_bearer_token(authorization)
        if token is None or token not in sessions:
            raise HTTPException(status_code=401, detail="Authentication required.")
        return token, sessions[token]

    @app.get("/api/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/api/login")
    def login(payload: LoginRequest) -> dict[str, str]:
        customer_id = payload.customer_id.strip()
        now = clock()

        lock_expiry = locked_until.get(customer_id)
        if lock_expiry is not None:
            if now < lock_expiry:
                raise HTTPException(
                    status_code=429,
                    detail="Too many failed login attempts. Please try again in 10 minutes.",
                )
            del locked_until[customer_id]

        if not check_login(customers, customer_id, payload.last4):
            recent = _prune(failed_logins[customer_id], now, _RATE_LIMIT_WINDOW_SECONDS)
            recent.append(now)
            failed_logins[customer_id] = recent
            if len(recent) >= _MAX_WRONG_LOGINS_PER_WINDOW:
                locked_until[customer_id] = now + _LOCKOUT_SECONDS
                failed_logins[customer_id] = []
                raise HTTPException(
                    status_code=429,
                    detail="Too many failed login attempts. Please try again in 10 minutes.",
                )
            raise HTTPException(status_code=401, detail=_WRONG_LOGIN_DETAIL)

        failed_logins.pop(customer_id, None)
        token = secrets.token_urlsafe(32)
        sessions[token] = customer_id
        log_event(
            "customer_login",
            f"login:{customer_id}",
            log_path=log_path,
            customer_id=customer_id,
        )
        customer = customers.get(customer_id, {})
        return {
            "token": token,
            "customer_id": customer_id,
            "name": str(customer.get("name", customer_id)),
        }

    @app.post("/api/logout")
    def logout(auth: tuple[str, str] = Depends(_require_customer)) -> dict[str, bool]:
        token, customer_id = auth
        sessions.pop(token, None)
        log_event(
            "customer_logout",
            f"logout:{customer_id}",
            log_path=log_path,
            customer_id=customer_id,
        )
        return {"ok": True}

    @app.post("/api/chat")
    def chat(
        payload: ChatRequest,
        auth: tuple[str, str] = Depends(_require_customer),
    ) -> dict[str, Any]:
        _token, customer_id = auth
        now = clock()
        recent = _prune(message_times[customer_id], now, _RATE_LIMIT_WINDOW_SECONDS)
        if len(recent) >= _MAX_MESSAGES_PER_WINDOW:
            message_times[customer_id] = recent
            raise HTTPException(
                status_code=429,
                detail="You have reached the limit of 20 messages in 10 minutes. Please try again shortly.",
            )
        recent.append(now)
        message_times[customer_id] = recent

        try:
            result = chat_once(_get_agent(), customer_id, payload.chat_id, payload.message)
        except Exception:
            result = {
                "reply": "Sorry, I could not complete that request. Please let me create a support ticket for our team.",
                "sources": [],
                "ticket": None,
            }

        log_event(
            "customer_chat",
            f"{customer_id}:{payload.chat_id}",
            log_path=log_path,
            customer_id=customer_id,
            has_ticket=result.get("ticket") is not None,
        )
        return {
            "chat_id": payload.chat_id,
            "reply": result["reply"],
            "sources": result["sources"],
            "ticket": result["ticket"],
        }

    @app.get("/api/tickets")
    def list_tickets(auth: tuple[str, str] = Depends(_require_customer)) -> dict[str, list[dict[str, Any]]]:
        _token, customer_id = auth
        resolved_desk = _get_desk()
        tickets = resolved_desk.for_customer(customer_id) if hasattr(resolved_desk, "for_customer") else []
        return {"tickets": tickets}

    return app


def create_default_app() -> FastAPI:
    """Create the default FastAPI app with lazy model/service initialization."""
    from copilot.config import get_model
    from copilot.customer_agent import load_customers
    from copilot.store import Store

    customers_path = Path("data/customers.json")
    customers = load_customers(customers_path) if customers_path.exists() else {}
    frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

    def _lazy_desk() -> Any:
        from copilot.tickets import TicketDesk

        return TicketDesk()

    def _lazy_search() -> Any:
        try:
            from copilot.knowledge import HelpSearch

            return HelpSearch()
        except Exception:
            return None

    return create_app(
        model=get_model,
        store=Store,
        desk=_lazy_desk,
        search=_lazy_search,
        customers=customers,
        frontend_origin=frontend_origin,
    )


app = create_default_app()
