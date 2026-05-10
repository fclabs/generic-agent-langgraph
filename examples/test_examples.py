"""Offline tests for patterns under examples/ (VC-202, VC-210)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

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
