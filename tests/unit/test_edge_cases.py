"""Edge-case model outputs (VC-028 / FR-017)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


def test_none_model_text_normalizes_to_empty_success() -> None:
    """VC-028: model returns no text (null block) → empty string, success.

    ``AIMessage(content=None)`` is rejected by LangChain's schema; a null text
    block exercises the same normalization path as FR-017.
    """
    # Given
    class _NoneContentModel:
        def invoke(self, messages: list[Any]) -> AIMessage:
            return AIMessage(content=[{"type": "text", "text": None}])

        async def ainvoke(self, messages: list[Any]) -> AIMessage:
            return self.invoke(messages)

    config = AgentConfig(agent_mode="minimal", role_persona="p")
    graph = create_agent(config, _NoneContentModel())
    # When
    out = graph.invoke({"messages": [HumanMessage(content="x")]})
    # Then
    assert out["output"].text == ""
    assert out["output"].completion_status == "success"
    # Clean: n/a


def test_empty_string_model_text_success() -> None:
    """VC-028: AIMessage with empty string content → success."""
    # Given
    class _EmptyStrModel:
        def invoke(self, messages: list[Any]) -> AIMessage:
            return AIMessage(content="")

        async def ainvoke(self, messages: list[Any]) -> AIMessage:
            return self.invoke(messages)

    config = AgentConfig(agent_mode="minimal", role_persona="p")
    graph = create_agent(config, _EmptyStrModel())
    # When
    out = graph.invoke({"messages": [HumanMessage(content="x")]})
    # Then
    assert out["output"].text == ""
    assert out["output"].completion_status == "success"
    # Clean: n/a
