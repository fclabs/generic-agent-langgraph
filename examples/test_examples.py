"""Offline tests for examples/ (VC-202, VC-203, VC-204, VC-205, VC-210)."""

from __future__ import annotations

from datetime import datetime as real_datetime
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from examples.conversation_memory import (
    ConversationSession,
    build_conversation_agent,
)
from examples.meal_suggestion import (
    Recipe,
    build_meal_agent,
    recipe_has_no_milk_via_inspect,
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
        "Expected turn-1 AIMessage 'first-reply' in second-call thread; "
        f"got {ai_contents!r}"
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


class _ToolThenTerminalModel:
    """First turn requests ``get_local_hour``; second turn finishes the run.

    Records each ``messages`` list it is invoked with so tests can introspect
    the thread for ``ToolMessage`` evidence (VC-204).
    """

    def __init__(self) -> None:
        self._turn = 0
        self.invocations: list[list[Any]] = []

    @property
    def turn(self) -> int:
        return self._turn

    def bind_tools(self, tools: object) -> _ToolThenTerminalModel:
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        self.invocations.append(list(messages))
        self._turn += 1
        if self._turn == 1:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "get_local_hour",
                        "args": {"tz_name": "UTC"},
                        "id": "call_hour",
                        "type": "tool_call",
                    }
                ],
            )
        return AIMessage(
            content="Lunch: tofu bowl. Ingredients: tofu, rice, soy sauce, kale.",
        )

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


class _FixedNoonDatetime:
    """Stand-in for ``datetime.datetime`` that pins ``now`` to local noon (VC-204)."""

    _FIXED = real_datetime(2025, 1, 1, 12, 0, 0)

    @classmethod
    def now(cls, tz: Any = None) -> real_datetime:
        if tz is None:
            return cls._FIXED
        return cls._FIXED.replace(tzinfo=tz)


def test_meal_agent_invokes_datetime_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    """VC-204: ReAct loop runs the datetime tool with a deterministic noon clock."""
    # Given
    monkeypatch.setattr(
        "examples.meal_suggestion.datetime", _FixedNoonDatetime, raising=True
    )
    model = _ToolThenTerminalModel()
    agent = build_meal_agent(model, enable_reflection=False)
    # When
    result = agent.invoke({"messages": [HumanMessage(content="Suggest lunch.")]})
    # Then
    assert result["output"].completion_status == "success"
    assert model.turn >= 2, "Expected at least one tool round-trip before terminal turn"
    # Evidence the tool actually ran: the second model invocation must see a
    # ToolMessage whose content reflects the fixed-noon clock (hour=12).
    second_invocation = model.invocations[1]
    tool_messages = [m for m in second_invocation if isinstance(m, ToolMessage)]
    assert tool_messages, "Tool node never produced a ToolMessage"
    assert any("hour=12" in (m.content or "") for m in tool_messages), (
        f"Datetime tool was not driven by the patched clock; tool outputs: "
        f"{[m.content for m in tool_messages]!r}"
    )
    # Clean: monkeypatch auto-teardown


def test_recipe_has_no_milk_via_inspect_positive() -> None:
    """VC-205 positive: ingredients free of milk synonyms → True."""
    # Given
    recipe = Recipe(name="Salad", ingredients=("lettuce", "tomato"))
    # When
    result = recipe_has_no_milk_via_inspect(recipe)
    # Then
    assert result is True
    # Clean: n/a


def test_recipe_has_no_milk_via_inspect_negative() -> None:
    """VC-205 negative: an obvious 'whole milk' token must trip the check."""
    # Given
    recipe = Recipe(name="Toast", ingredients=("bread", "whole milk"))
    # When
    result = recipe_has_no_milk_via_inspect(recipe)
    # Then
    assert result is False
    # Clean: n/a
