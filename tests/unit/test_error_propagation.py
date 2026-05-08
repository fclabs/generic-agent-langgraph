"""Provider error propagation (VC-012 / BR-004)."""

from __future__ import annotations

from langchain_core.messages import HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


def test_connection_error_observable_on_output() -> None:
    """VC-012: stub raises ConnectionError → error status; exception in ``errors``."""
    # Given
    class _NetFailModel:
        def invoke(self, messages: object) -> object:
            raise ConnectionError("peer reset")

        async def ainvoke(self, messages: object) -> object:
            raise ConnectionError("peer reset")

    config = AgentConfig(agent_mode="minimal", role_persona="r")
    graph = create_agent(config, _NetFailModel())
    # When
    out = graph.invoke({"messages": [HumanMessage(content="hi")]})
    # Then
    o = out["output"]
    assert o.completion_status == "error"
    assert o.text == ""
    assert o.errors is not None
    assert len(o.errors) == 1
    assert isinstance(o.errors[0], ConnectionError)
    # Clean: n/a
