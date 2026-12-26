from __future__ import annotations

import re
from pathlib import Path


WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def test_W1_to_W7_web_chat_has_required_controls_and_backend_contract() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    script = (WEB_DIR / "app.js").read_text(encoding="utf-8")

    for control_id in (
        "login-form",
        "customer-id",
        "last4",
        "chat-form",
        "message-input",
        "send-button",
        "typing-indicator",
        "my-tickets-button",
        "tickets-panel",
        "talk-to-person",
        "new-chat",
        "logout",
    ):
        assert f'id="{control_id}"' in html

    for route in ("/api/login", "/api/chat", "/api/tickets", "/api/logout"):
        assert route in script
    assert "message__sources" in script
    assert "ticket-reference" in script
    assert "Authorization" in script
    assert "Bearer " in script
    assert "sessionStorage" in script


def test_W3_W4_and_W5_render_only_customer_visible_fields() -> None:
    script = (WEB_DIR / "app.js").read_text(encoding="utf-8")

    assert "response.reply" in script
    assert "response.sources" in script
    assert "response.ticket" in script
    assert "cleanAssistantReply(response.reply)" in script
    assert "cleanAssistantReply" in script
    assert "ticket.staff_reply" in script
    assert "ticket.internal_note" not in script
    for metadata_field in (
        "ticket.customer_id",
        "response.signature",
        "response.metadata",
        "response.model",
        "response.tool_calls",
    ):
        assert metadata_field not in script


def test_W8_web_assets_are_responsive_and_contain_no_backend_secrets() -> None:
    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    css = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    script = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    all_assets = "\n".join((html, css, script))

    assert re.search(r"@media\s*\(max-width:\s*\d+px\)", css)
    assert 'name="viewport"' in html
    assert not re.search(r"AIza[0-9A-Za-z_-]{12,}", all_assets)
    assert "GOOGLE_API_KEY" not in all_assets
    assert "QDRANT_API_KEY" not in all_assets
    assert "PINECONE_API_KEY" not in all_assets
    assert 'data-api-base-url="http://localhost:8000"' in html
    assert "innerHTML" not in script
