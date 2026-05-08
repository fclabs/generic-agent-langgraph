"""Default logging hygiene (VC-022 / BR-007)."""

from __future__ import annotations

import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


@pytest.fixture
def caplog_for_generic_agent(
    caplog: pytest.LogCaptureFixture,
) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO)
    for name in (
        "generic_agent",
        "generic_agent.graphs.minimal",
        "generic_agent.graphs.react",
        "generic_agent.graphs.reflection",
    ):
        logging.getLogger(name).setLevel(logging.INFO)
    return caplog


def test_minimal_happy_path_info_logs_exclude_assembled_prompt(
    caplog_for_generic_agent: pytest.LogCaptureFixture,
) -> None:
    """VC-022: INFO logs in a happy minimal run omit assembled prompt secret."""
    # Given
    probe = "VC022_ASSEMBLED_PROMPT_PROBE_a1b2c3d4"
    stub_content = "ok-response"

    class _Stub:
        def invoke(self, messages: object) -> AIMessage:
            return AIMessage(content=stub_content)

        async def ainvoke(self, messages: object) -> AIMessage:
            return AIMessage(content=stub_content)

    config = AgentConfig(
        agent_mode="minimal",
        role_persona="RolePersona",
        instructions_task=probe,
    )
    graph = create_agent(config, _Stub())
    # When
    out = graph.invoke({"messages": [HumanMessage(content="user q")]})
    # Then
    assert out["output"].completion_status == "success"
    blob = " ".join(r.getMessage() for r in caplog_for_generic_agent.records)
    assert probe not in blob
    # Clean: n/a
