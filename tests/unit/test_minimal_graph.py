"""Minimal-mode graph behavior (VC-016, VC-017, VC-024, VC-028)."""

from __future__ import annotations

import asyncio
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent
from generic_agent.graphs.minimal import build_minimal_graph


class RecordingStubModel:
    """Stub chat model that records the last message list passed to invoke."""

    def __init__(self, content: str | None = "ok") -> None:
        self.content = content
        self.last_messages: list[Any] | None = None

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.last_messages = list(messages)
        return AIMessage(content=self.content)

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


def _config(**kwargs: Any) -> AgentConfig:
    base: dict[str, Any] = {
        "agent_mode": "minimal",
        "role_persona": "SpyPersonaOnlyInSystem",
    }
    base.update(kwargs)
    return AgentConfig(**base)


def test_system_message_channel() -> None:
    """VC-016: assembled prompt is SystemMessage at 0; HumanMessage has no role text."""
    # Given
    stub = RecordingStubModel()
    config = _config(
        instructions_task="Do the secret task.",
        context_background="CTX",
    )
    graph = build_minimal_graph(config, stub)
    user_text = "What is the weather?"
    # When
    graph.invoke({"messages": [HumanMessage(content=user_text)]})
    # Then
    assert stub.last_messages is not None
    msgs = stub.last_messages
    assert len(msgs) >= 2
    assert isinstance(msgs[0], SystemMessage)
    assert "SpyPersonaOnlyInSystem" in msgs[0].content
    assert "Do the secret task." in msgs[0].content
    assert isinstance(msgs[1], HumanMessage)
    assert msgs[1].content == user_text
    assert "SpyPersonaOnlyInSystem" not in (msgs[1].content or "")
    # Clean: n/a


def test_system_message_replaces_existing_at_index_zero() -> None:
    """FR-009: existing SystemMessage at 0 is replaced by assembled prompt."""
    # Given
    stub = RecordingStubModel()
    config = _config(role_persona="NewSys")
    graph = build_minimal_graph(config, stub)
    # When
    graph.invoke(
        {
            "messages": [
                SystemMessage(content="OLD"),
                HumanMessage(content="hi"),
            ]
        }
    )
    # Then
    assert stub.last_messages is not None
    assert isinstance(stub.last_messages[0], SystemMessage)
    assert stub.last_messages[0].content != "OLD"
    assert "NewSys" in stub.last_messages[0].content
    # Clean: n/a


def test_empty_graph_shape() -> None:
    """VC-017: same config and model compile to identical graph topology."""
    # Given
    stub = RecordingStubModel()
    config = _config()
    # When
    g1 = build_minimal_graph(config, stub)
    g2 = build_minimal_graph(config, stub)
    # Then
    gr1, gr2 = g1.get_graph(), g2.get_graph()
    assert set(gr1.nodes.keys()) == set(gr2.nodes.keys())
    assert gr1.edges == gr2.edges
    # Clean: n/a


def test_no_human_messages_still_success() -> None:
    """VC-024: stub accepts thread with no HumanMessage; completion_status success."""
    # Given
    stub = RecordingStubModel(content="solo")
    config = _config()
    graph = create_agent(config, stub)
    # When
    out = graph.invoke({"messages": []})
    # Then
    assert out["output"].text == "solo"
    assert out["output"].completion_status == "success"
    # Clean: n/a


def test_empty_model_content_success() -> None:
    """VC-028: empty string model content yields text '' and success."""
    # Given
    stub = RecordingStubModel(content="")
    config = _config()
    graph = create_agent(config, stub)
    # When
    out = graph.invoke({"messages": []})
    # Then
    assert out["output"].text == ""
    assert out["output"].completion_status == "success"
    # Clean: n/a


def test_model_error_yields_error_status() -> None:
    """Error path: model raises → structured error output (FR-008)."""
    # Given
    class BoomModel:
        def invoke(self, messages: object) -> object:
            raise RuntimeError("provider down")

        async def ainvoke(self, messages: object) -> object:
            raise RuntimeError("provider down")

    config = _config()
    graph = create_agent(config, BoomModel())
    # When
    out = graph.invoke({"messages": []})
    # Then
    assert out["output"].completion_status == "error"
    assert out["output"].text == ""
    # Clean: n/a


def test_ainvoke_sync_wrapper() -> None:
    """Exercise ainvoke via asyncio.run when pytest-asyncio is not required."""
    # Given
    stub = RecordingStubModel(content="async-ok")
    config = _config()
    graph = create_agent(config, stub)
    # When
    out = asyncio.run(graph.ainvoke({"messages": []}))
    # Then
    assert out["output"].text == "async-ok"
    # Clean: n/a
