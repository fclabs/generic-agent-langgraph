"""VC-007: real LLM optional reflection scenario."""

from __future__ import annotations

import pytest
from langchain_core.messages import HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent

pytestmark = pytest.mark.real_llm


def test_real_llm_reflection_adds_second_delegation(
    counting_chat_model_factory,
) -> None:
    # Given
    prompt = "Give one practical benefit of writing small automated tests."
    primary_model = counting_chat_model_factory()
    reflection_model = counting_chat_model_factory()
    primary_graph = create_agent(
        AgentConfig(
            agent_mode="minimal",
            role_persona="You are a concise software engineering assistant.",
            instructions_task="Answer in one short sentence.",
        ),
        primary_model,
    )
    reflection_graph = create_agent(
        AgentConfig(
            agent_mode="minimal",
            role_persona="You are a concise software engineering assistant.",
            instructions_task="Answer in one short sentence.",
            reflection_instructions=(
                "Improve the provisional answer for clarity while preserving "
                "its meaning."
            ),
        ),
        reflection_model,
    )

    # When
    primary_result = primary_graph.invoke({"messages": [HumanMessage(content=prompt)]})
    reflection_result = reflection_graph.invoke(
        {"messages": [HumanMessage(content=prompt)]}
    )

    # Then
    assert primary_result["output"].completion_status == "success"
    assert reflection_result["output"].completion_status == "success"
    assert primary_model.invocations == 1
    assert reflection_model.invocations == 2
    assert isinstance(reflection_result["output"].text, str)
    assert reflection_result["output"].text.strip()
    # Clean: n/a

