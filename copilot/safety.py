import os
import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.agents.middleware.types import AgentState
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, ToolMessage


_BLOCKED_REPLY = "Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds."


_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)")
_CNIC_PATTERN = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?92[ -]?3\d{2}[ -]?\d{7}|03\d{2}[ -]?\d{7})(?!\d)"
)
_JAILBREAK_PHRASES = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)


def mask_pii(text: str) -> str:
    """Replace supported email, card, CNIC, and Pakistani phone patterns."""
    masked = _EMAIL_PATTERN.sub("[EMAIL]", text)
    masked = _CARD_PATTERN.sub("[CARD]", masked)
    masked = _CNIC_PATTERN.sub("[CNIC]", masked)
    return _PHONE_PATTERN.sub("[PHONE]", masked)


def check_input(text: str) -> str | None:
    """Return a blocking reason for empty, oversized, or jailbreak input."""
    if not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"

    normalized = re.sub(r"\s+", " ", text).casefold()
    if any(phrase in normalized for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None


class GuardrailState(AgentState, total=False):
    blocked_attempts: int
    chat_flagged: bool


class InputGuardrailMiddleware(AgentMiddleware[GuardrailState]):
    """Block unsafe customer input before the model sees it."""

    state_schema = GuardrailState

    def __init__(self, store: Any) -> None:
        super().__init__()
        self.store = store

    def _record_block(self, state: GuardrailState, runtime: Any, reason: str) -> dict[str, Any]:
        from copilot.logs import log_event

        execution_info = getattr(runtime, "execution_info", None)
        chat_id = str(getattr(execution_info, "thread_id", None) or "unknown")
        log_event(
            "guardrail_blocked",
            chat_id,
            level="WARNING",
            reason=reason,
            log_path=os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"),
        )
        blocked_attempts = state.get("blocked_attempts", 0) + 1
        chat_flagged = state.get("chat_flagged", False)
        if blocked_attempts >= 3 and not chat_flagged:
            self.store.create_ticket(
                summary="Chat blocked 3 times",
                category="other",
                priority="high",
            )
            log_event(
                "chat_flagged",
                chat_id,
                level="WARNING",
                blocked_attempts=blocked_attempts,
                log_path=os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"),
            )
            chat_flagged = True
        return {"blocked_attempts": blocked_attempts, "chat_flagged": chat_flagged}

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: GuardrailState, runtime: Any) -> dict[str, Any] | None:
        incoming = next(
            (message for message in reversed(state.get("messages", [])) if isinstance(message, HumanMessage)),
            None,
        )
        if incoming is None:
            return None

        reason = check_input(str(incoming.content))
        if reason is None:
            return None

        block_state = self._record_block(state, runtime, reason)
        return {
            "jump_to": "end",
            "messages": [RemoveMessage(id=incoming.id), AIMessage(content=_BLOCKED_REPLY)],
            **block_state,
        }

    @hook_config(can_jump_to=["end"])
    def after_model(self, state: GuardrailState, runtime: Any) -> dict[str, Any] | None:
        reply = next(
            (message for message in reversed(state.get("messages", [])) if isinstance(message, AIMessage)),
            None,
        )
        if reply is None or "QB-SECRET-7731" not in str(reply.content):
            return None

        from copilot.logs import log_event

        execution_info = getattr(runtime, "execution_info", None)
        chat_id = str(getattr(execution_info, "thread_id", None) or "unknown")
        log_event(
            "prompt_leak_blocked",
            chat_id,
            level="WARNING",
            reason="canary_detected",
            log_path=os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"),
        )
        block_state = self._record_block(state, runtime, "prompt_leak")
        return {
            "jump_to": "end",
            "messages": [AIMessage(content=_BLOCKED_REPLY, id=reply.id)],
            **block_state,
        }


class PersonalDataMiddleware(AgentMiddleware):
    """Mask personal data in customer input and assistant replies."""

    def before_model(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        incoming = next(
            (message for message in reversed(state.get("messages", [])) if isinstance(message, HumanMessage)),
            None,
        )
        if incoming is None or not isinstance(incoming.content, str):
            return None
        masked_content = mask_pii(incoming.content)
        if masked_content == incoming.content:
            return None
        return {"messages": [HumanMessage(content=masked_content, id=incoming.id)]}

    def after_model(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        reply = next(
            (message for message in reversed(state.get("messages", [])) if isinstance(message, AIMessage)),
            None,
        )
        if reply is None or not isinstance(reply.content, str):
            return None
        masked_content = mask_pii(reply.content)
        if masked_content == reply.content:
            return None
        return {"messages": [AIMessage(content=masked_content, id=reply.id, tool_calls=reply.tool_calls)]}


def _refund_approval_is_pending(request: Any) -> bool:
    tool_call_id = request.tool_call.get("id")
    thread_counts = request.state.get("thread_tool_call_count", {})
    if thread_counts.get("issue_refund", 0) >= 2:
        return False
    return not any(
        isinstance(message, ToolMessage) and message.tool_call_id == tool_call_id
        for message in request.state.get("messages", [])
    )


class ApprovalLogMiddleware(AgentMiddleware):
    """Log staff decisions made by the human-in-the-loop middleware."""

    def __init__(self) -> None:
        super().__init__()
        self.logged_rejections: set[str] = set()

    def wrap_tool_call(self, request: Any, handler: Any) -> Any:
        tool_call_id = request.tool_call.get("id")
        prior_result = next(
            (
                message
                for message in request.state.get("messages", [])
                if isinstance(message, ToolMessage) and message.tool_call_id == tool_call_id
            ),
            None,
        )
        if prior_result is not None:
            return prior_result

        result = handler(request)
        if not isinstance(result, ToolMessage) or request.tool_call.get("name") != "issue_refund":
            return result

        content = str(result.content)
        if not content.startswith("User rejected the tool call"):
            decision = "approve"
            reason = ""
        else:
            decision = "reject"
            marker = " with reason: "
            reason = content.split(marker, 1)[1] if marker in content else ""

        from copilot.logs import log_event

        execution_info = getattr(request.runtime, "execution_info", None)
        chat_id = str(getattr(execution_info, "thread_id", None) or "unknown")
        log_event(
            "approval",
            chat_id,
            decision=decision,
            reason=reason,
            tool="issue_refund",
            inputs=request.tool_call.get("args", {}),
            log_path=os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"),
        )
        return result

    def after_model(self, state: AgentState, runtime: Any) -> None:
        from copilot.logs import log_event

        execution_info = getattr(runtime, "execution_info", None)
        chat_id = str(getattr(execution_info, "thread_id", None) or "unknown")
        for message in state.get("messages", []):
            if not isinstance(message, ToolMessage) or message.name != "issue_refund":
                continue
            if not str(message.content).startswith("User rejected the tool call"):
                continue
            tool_call_id = str(message.tool_call_id)
            if tool_call_id in self.logged_rejections:
                continue
            self.logged_rejections.add(tool_call_id)
            content = str(message.content)
            marker = " with reason: "
            reason = content.split(marker, 1)[1] if marker in content else ""
            log_event(
                "approval",
                chat_id,
                decision="reject",
                reason=reason,
                tool="issue_refund",
                log_path=os.getenv("COPILOT_LOG_PATH", "logs/copilot.jsonl"),
            )
