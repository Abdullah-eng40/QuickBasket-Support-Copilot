from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field


class ScriptedChatModel(BaseChatModel):
    """A deterministic model fake that records inputs and can script tool calls."""

    responses: list[AIMessage] = Field(default_factory=list)
    received_messages: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)

    def __init__(self, responses: list[AIMessage]) -> None:
        super().__init__()
        self.responses = list(responses)
        self.received_messages = []
        self.bound_tools = []

    @property
    def _llm_type(self) -> str:
        return "scripted-test-model"

    def bind_tools(self, tools: list[Any], **kwargs: Any) -> ScriptedChatModel:
        self.bound_tools = list(tools)
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.received_messages.append(list(messages))
        if not self.responses:
            raise AssertionError("The scripted fake model has no replies left.")
        response = self.responses.pop(0)
        return ChatResult(generations=[ChatGeneration(message=response)])
