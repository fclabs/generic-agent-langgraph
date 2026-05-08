"""ReAct graph behavior (VC-006, VC-009, VC-013, VC-015, VC-017)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent
from generic_agent.graphs.react import build_react_graph


@tool
def _noop_tool() -> str:
    """Stub tool for ReAct tests."""
    return "noop-result"


@tool
def _exploding_tool() -> str:
    """Tool that always fails (VC-013)."""
    raise RuntimeError("tool boom")


class _AlwaysToolCallModel:
    """Stub model that always requests the given tool name."""

    def __init__(self, tool_name: str = "_noop_tool") -> None:
        self._tool_name = tool_name

    def bind_tools(self, tools: object) -> _AlwaysToolCallModel:
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": self._tool_name,
                    "args": {},
                    "id": "call_always",
                    "type": "tool_call",
                }
            ],
        )

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


class _OneToolThenTerminalModel:
    """First turn: tool call; second turn: plain assistant text."""

    def __init__(self, tool_name: str = "_noop_tool") -> None:
        self._tool_name = tool_name
        self._turn = 0

    def bind_tools(self, tools: object) -> _OneToolThenTerminalModel:
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        self._turn += 1
        if self._turn == 1:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": self._tool_name,
                        "args": {},
                        "id": "call_once",
                        "type": "tool_call",
                    }
                ],
            )
        return AIMessage(content="final-answer")

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


class _TerminalOnlyModel:
    """Single assistant message, no tool calls."""

    def bind_tools(self, tools: object) -> _TerminalOnlyModel:
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(content="direct")

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        return self.invoke(messages)


class _ModelSpy:
    """Counts every ``invoke`` / ``ainvoke`` on the tool-bound runnable (VC-015)."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.invocations = 0

    def bind_tools(self, tools: Any) -> _BoundSpy:
        return _BoundSpy(self._inner.bind_tools(tools), self)


class _BoundSpy:
    def __init__(self, bound: Any, parent: _ModelSpy) -> None:
        self._bound = bound
        self._parent = parent

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self._parent.invocations += 1
        # Match ``build_react_graph`` / minimal graph: single-arg ``invoke(messages)``.
        # Forwarding ``config`` breaks lightweight stubs that only accept the message list.
        return self._bound.invoke(input)

    async def ainvoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self._parent.invocations += 1
        return await self._bound.ainvoke(input)


def _react_config(**kwargs: Any) -> AgentConfig:
    base: dict[str, Any] = {
        "agent_mode": "react",
        "role_persona": "ReActTester",
        "tools": (_noop_tool,),
    }
    base.update(kwargs)
    return AgentConfig(**base)


def test_max_iterations_cutoff() -> None:
    """VC-006: low cap + model always requesting tools → max_iterations; BR-006: no reflection."""
    # Given
    config = _react_config(
        max_react_iterations=1,
        reflection_instructions="reflect me",
    )
    graph = create_agent(config, _AlwaysToolCallModel())
    # When
    out = graph.invoke({"messages": [HumanMessage(content="hi")]})
    # Then
    assert out["output"].completion_status == "max_iterations"
    assert out["output"].text == ""
    # Clean: n/a


def test_tool_exception() -> None:
    """VC-013: tool raises → error status; run terminates."""
    # Given
    config = _react_config(tools=(_exploding_tool,), max_react_iterations=10)
    graph = create_agent(config, _AlwaysToolCallModel("_exploding_tool"))
    # When
    out = graph.invoke({"messages": [HumanMessage(content="go")]})
    # Then
    assert out["output"].completion_status == "error"
    assert out["output"].text == ""
    # Clean: n/a


def test_step_counts() -> None:
    """VC-015: spy sees 1 model call without tools, 2 with one tool round."""
    # Given
    spy0 = _ModelSpy(_TerminalOnlyModel())
    cfg0 = _react_config()
    g0 = build_react_graph(cfg0, spy0, cfg0.tools)
    spy1 = _ModelSpy(_OneToolThenTerminalModel())
    cfg1 = _react_config()
    g1 = build_react_graph(cfg1, spy1, cfg1.tools)
    # When
    g0.invoke({"messages": [HumanMessage(content="a")]})
    g1.invoke({"messages": [HumanMessage(content="b")]})
    # Then
    assert spy0.invocations == 1
    assert spy1.invocations == 2
    # Clean: n/a


def test_graph_shape_determinism() -> None:
    """VC-017: same react config compiles to identical topology."""
    # Given
    stub = _TerminalOnlyModel()
    config = _react_config(max_react_iterations=3)
    # When
    g1 = build_react_graph(config, stub, config.tools)
    g2 = build_react_graph(config, stub, config.tools)
    # Then
    gr1, gr2 = g1.get_graph(), g2.get_graph()
    assert set(gr1.nodes.keys()) == set(gr2.nodes.keys())
    assert gr1.edges == gr2.edges
    # Clean: n/a


def test_multi_instance_independence() -> None:
    """VC-009: two graphs + spies keep separate invocation counts."""
    # Given
    spy_a = _ModelSpy(_TerminalOnlyModel())
    spy_b = _ModelSpy(_TerminalOnlyModel())
    cfg = _react_config()
    ga = build_react_graph(cfg, spy_a, cfg.tools)
    gb = build_react_graph(cfg, spy_b, cfg.tools)
    # When
    ga.invoke({"messages": []})
    gb.invoke({"messages": []})
    gb.invoke({"messages": []})
    # Then
    assert spy_a.invocations == 1
    assert spy_b.invocations == 2
    # Clean: n/a
