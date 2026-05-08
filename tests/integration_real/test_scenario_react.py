"""VC-005: real LLM ReAct tool-use scenario."""

from __future__ import annotations

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent

pytestmark = pytest.mark.real_llm

SENTINEL_TIME = "REAL_LLM_SENTINEL_TIME_1730"


def test_real_llm_react_uses_tool_and_returns_sentinel(
    counting_chat_model_factory,
) -> None:
    # Given
    calls: list[str] = []

    @tool
    def get_current_time() -> str:
        """Return the current time string required to answer the user."""
        calls.append("called")
        return SENTINEL_TIME

    model = counting_chat_model_factory()
    config = AgentConfig(
        agent_mode="react",
        role_persona=(
            "You are a tool-using assistant. Use tools when the user asks for "
            "current time data."
        ),
        instructions_task=(
            "When a tool returns a sentinel value, include that exact sentinel "
            "value in the final answer."
        ),
        tools=(get_current_time,),
        max_react_iterations=5,
    )
    graph = create_agent(config, model)

    # When
    result = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Call get_current_time, then answer with the exact "
                        "string returned by that tool."
                    )
                )
            ]
        }
    )

    # Then
    assert result["output"].completion_status == "success"
    assert calls
    assert SENTINEL_TIME in result["output"].text
    # Clean: n/a

