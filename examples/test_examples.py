"""Offline tests for patterns under examples/ (VC-202, VC-203, VC-210)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from examples.conversation_memory import (
    ConversationSession,
    build_conversation_agent,
)
from examples.simple_summarization import build_summarization_agent


class _RecordingStubModel:
    """Records the last message list and returns fixed assistant text."""

    def __init__(self, content: str = "stub-reply") -> None:
        self.content = content
        self.last_messages: list[Any] | None = None

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.last_messages = list(messages)
        return AIMessage(content=self.content)

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


class _RaisingStubModel:
    """Stub model whose ``invoke`` always raises ``Exception('model error')``."""

    def invoke(self, messages: list[Any]) -> AIMessage:
        raise Exception("model error")

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


def test_summarization_minimal_success() -> None:
    # Given
    stub = _RecordingStubModel(content="• One\n• Two")
    agent = build_summarization_agent(stub)
    # When
    result = agent.invoke(
        {"messages": [HumanMessage(content="Long paragraph about cats and dogs.")]}
    )
    # Then
    assert result["output"].completion_status == "success"
    assert result["output"].text == "• One\n• Two"
    assert result["output"].text  # non-empty
    assert stub.last_messages is not None
    assert isinstance(stub.last_messages[0], SystemMessage)
    # Clean: n/a


def test_summarization_propagates_or_marks_error_on_model_failure() -> None:
    """VC-210: model raises → agent must not silently report success.

    The library's documented contract (see tests/unit/test_minimal_graph.py
    ``test_model_error_yields_error_status``) is to capture the error and
    expose it through ``output.completion_status != "success"``. This test
    accepts either contract (propagate the exception or surface a non-success
    status) so it pins the negative guarantee rather than a specific shape.
    """
    # Given
    agent = build_summarization_agent(_RaisingStubModel())
    # When / Then
    try:
        result = agent.invoke({"messages": [HumanMessage(content="anything")]})
    except Exception as exc:
        # Exception propagated to the caller — acceptable per VC-210.
        assert "model error" in str(exc)
        return

    output = result["output"]
    assert output.completion_status != "success", (
        "VC-210 violation: agent reported success despite a model exception "
        f"(status={output.completion_status!r}, text={output.text!r})."
    )
    # Clean: n/a


def test_conversation_session_second_turn_includes_prior_turn() -> None:
    """VC-203: second invoke sees the first turn in ``messages`` after system@0.

    BR-201: short-term memory is owned by the caller; the session keeps a
    plain list of LangChain messages — no library buffer.
    """
    # Given
    stub = _RecordingStubModel(content="first-reply")
    agent = build_conversation_agent(stub)
    session = ConversationSession(agent)
    # When
    session.say("My name is Ada.")
    stub.content = "second-reply"
    session.say("What is my name?")
    # Then
    assert stub.last_messages is not None
    thread = stub.last_messages
    assert isinstance(thread[0], SystemMessage)
    human_contents = [m.content for m in thread if isinstance(m, HumanMessage)]
    ai_contents = [m.content for m in thread if isinstance(m, AIMessage)]
    assert human_contents[:2] == ["My name is Ada.", "What is my name?"], (
        f"Expected prior HumanMessage to precede the new one; got {human_contents!r}"
    )
    assert "first-reply" in ai_contents, (
        f"Expected turn-1 AIMessage 'first-reply' in second-call thread; got {ai_contents!r}"
    )
    first_human_idx = next(
        i for i, m in enumerate(thread) if isinstance(m, HumanMessage)
    )
    first_ai_idx = next(i for i, m in enumerate(thread) if isinstance(m, AIMessage))
    assert first_human_idx < first_ai_idx, (
        "Order violated: turn-1 HumanMessage must appear before turn-1 AIMessage"
    )
    # BR-201: ConversationSession owns its own list (no hidden library buffer).
    assert isinstance(session.messages, list)
    assert len(session.messages) == 4  # H1, A1, H2, A2
    # Clean: n/a
