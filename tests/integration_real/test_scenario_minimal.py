"""VC-004: real LLM minimal-mode scenario."""

from __future__ import annotations

import pytest
from langchain_core.messages import HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent

pytestmark = pytest.mark.real_llm


def test_real_llm_minimal_single_call(counting_chat_model_factory) -> None:
    # Given
    model = counting_chat_model_factory()
    config = AgentConfig(
        agent_mode="minimal",
        role_persona="You are a concise factual assistant.",
        instructions_task="Answer directly in one short sentence.",
    )
    graph = create_agent(config, model)

    # When
    result = graph.invoke(
        {
            "messages": [
                HumanMessage(content="What color is the sky on a clear day?")
            ]
        }
    )

    # Then
    assert result["output"].completion_status == "success"
    assert isinstance(result["output"].text, str)
    assert result["output"].text.strip()
    assert model.invocations == 1
    # Clean: n/a

