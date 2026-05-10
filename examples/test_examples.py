"""Tests for examples/: live LLM scenarios + deterministic helpers.

Agent scenarios (**FR-202**–**FR-204**) run against a real chat model when
``GENERIC_AGENT_REAL_LLM=1`` and tracing/provider env vars are set (``real_llm``
marker). Inspect-only checks (**VC-205**) stay offline.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from tests.integration_real.live_llm_env import CountingChatModel

from examples.conversation_memory import ConversationSession, build_conversation_agent
from examples.meal_suggestion import (
    Recipe,
    build_meal_agent,
    recipe_has_no_milk_via_inspect,
)
from examples.simple_summarization import build_summarization_agent


@pytest.mark.real_llm
def test_summarization_minimal_success(real_chat_model: object) -> None:
    # Given
    agent = build_summarization_agent(real_chat_model)
    paragraph = (
        "Domestic cats are small carnivorous mammals. Dogs were domesticated "
        "from wolves thousands of years ago. Both are popular pets worldwide."
    )
    # When
    result = agent.invoke({"messages": [HumanMessage(content=paragraph)]})
    # Then
    assert result["output"].completion_status == "success"
    text = result["output"].text.strip().lower()
    assert text
    assert any(k in text for k in ("cat", "dog", "pet"))
    # Clean: LangSmith client teardown via examples/conftest.py session hook


@pytest.mark.real_llm
def test_conversation_session_second_turn_includes_prior_turn(
    real_chat_model: object,
) -> None:
    """VC-203: second invoke sees prior turn in ``messages`` after system@0."""
    # Given
    agent = build_conversation_agent(real_chat_model)
    session = ConversationSession(agent)
    # When
    session.say("My name is Ada.")
    reply2 = session.say("What is my name?")
    # Then
    assert "ada" in reply2.lower()
    assert isinstance(session.messages[0], HumanMessage)
    assert isinstance(session.messages[-1], AIMessage)
    assert len(session.messages) == 4
    # Clean: n/a


@pytest.mark.real_llm
def test_meal_agent_invokes_datetime_tool(
    counting_chat_model_factory: Callable[[], CountingChatModel],
) -> None:
    """VC-204: ReAct loop reaches the datetime tool with a live model."""
    # Given
    model = counting_chat_model_factory()
    agent = build_meal_agent(model, enable_reflection=False)
    # When
    result = agent.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Suggest a lunch idea. First call get_local_hour with "
                        "tz_name UTC, then propose the meal using that hour."
                    )
                )
            ]
        }
    )
    # Then
    assert result["output"].completion_status == "success"
    assert model.invocations >= 2, (
        "Expected at least one tool round-trip before the final assistant turn"
    )
    # Clean: n/a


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
