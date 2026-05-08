"""Optional reflection after primary success (VC-007, VC-015, BR-006)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool

from generic_agent.config import AgentConfig
from generic_agent.graphs.minimal import build_minimal_graph
from generic_agent.graphs.react import build_react_graph


class _MinimalModelSpy:
    """Counts ``invoke`` on an unbound minimal-graph model."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.invocations = 0

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self.invocations += 1
        return self._inner.invoke(input)


class _TwoPhaseStub:
    """First call returns draft; second returns polished (reflection)."""

    def __init__(self) -> None:
        self._n = 0

    def invoke(self, messages: list[Any]) -> AIMessage:
        self._n += 1
        if self._n == 1:
            return AIMessage(content="draft-answer")
        return AIMessage(content="refined-answer")


class _FirstOkSecondRaises:
    """Primary succeeds; reflection call raises."""

    def __init__(self) -> None:
        self._n = 0

    def invoke(self, messages: list[Any]) -> AIMessage:
        self._n += 1
        if self._n == 1:
            return AIMessage(content="draft")
        raise RuntimeError("reflection failed")


@tool
def _noop_tool() -> str:
    """Stub tool."""
    return "ok"


@tool
def _exploding_tool() -> str:
    """Tool that fails."""
    raise RuntimeError("tool boom")


class _TerminalOnlyModel:
    """One assistant message, no tool calls."""

    def bind_tools(self, tools: object) -> _TerminalOnlyModel:
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        return AIMessage(content="direct")


class _AlwaysToolCallModel:
    """Always emits a tool call."""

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
                    "id": "tc",
                    "type": "tool_call",
                }
            ],
        )


class _ReactModelSpy:
    """Counts agent ``bind_tools`` delegations and direct ``invoke`` (reflection)."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.invocations = 0

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self.invocations += 1
        return self._inner.invoke(input)

    def bind_tools(self, tools: Any) -> _BoundReactSpy:
        return _BoundReactSpy(self._inner.bind_tools(tools), self)


class _BoundReactSpy:
    def __init__(self, bound: Any, parent: _ReactModelSpy) -> None:
        self._bound = bound
        self._parent = parent

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self._parent.invocations += 1
        return self._bound.invoke(input)


def _minimal_cfg(**kwargs: Any) -> AgentConfig:
    base: dict[str, Any] = {
        "agent_mode": "minimal",
        "role_persona": "R",
    }
    base.update(kwargs)
    return AgentConfig(**base)


def _react_cfg(**kwargs: Any) -> AgentConfig:
    base: dict[str, Any] = {
        "agent_mode": "react",
        "role_persona": "R",
        "tools": (_noop_tool,),
    }
    base.update(kwargs)
    return AgentConfig(**base)


def test_reflection_runs_on_success() -> None:
    """VC-007: success + instructions → second delegation; text updated."""
    # Given
    inner = _TwoPhaseStub()
    spy = _MinimalModelSpy(inner)
    cfg = _minimal_cfg(reflection_instructions="Improve brevity.")
    g = build_minimal_graph(cfg, spy)
    # When
    out = g.invoke({"messages": [HumanMessage(content="hi")]})
    # Then
    assert spy.invocations == 2
    assert out["output"].completion_status == "success"
    assert out["output"].text == "refined-answer"
    # Clean: n/a


def test_react_reflection_adds_one_delegation() -> None:
    """VC-015: ReAct terminal success with reflection → one extra model delegation."""
    # Given
    cfg_plain = _react_cfg()
    cfg_reflect = _react_cfg(reflection_instructions="Polish the answer.")
    spy_plain = _ReactModelSpy(_TerminalOnlyModel())
    spy_reflect = _ReactModelSpy(_TerminalOnlyModel())
    g_plain = build_react_graph(cfg_plain, spy_plain, cfg_plain.tools)
    g_reflect = build_react_graph(cfg_reflect, spy_reflect, cfg_reflect.tools)
    # When
    g_plain.invoke({"messages": [HumanMessage(content="a")]})
    g_reflect.invoke({"messages": [HumanMessage(content="a")]})
    # Then
    assert spy_plain.invocations == 1
    assert spy_reflect.invocations == 2
    # Clean: n/a


def test_reflection_skipped_on_max_iterations() -> None:
    """BR-006: max_iterations exit does not add a reflection delegation."""
    # Given
    cfg_off = _react_cfg(max_react_iterations=1)
    cfg_on = _react_cfg(
        max_react_iterations=1,
        reflection_instructions="Reflect anyway",
    )
    spy_off = _ReactModelSpy(_AlwaysToolCallModel())
    spy_on = _ReactModelSpy(_AlwaysToolCallModel())
    g_off = build_react_graph(cfg_off, spy_off, cfg_off.tools)
    g_on = build_react_graph(cfg_on, spy_on, cfg_on.tools)
    # When
    o_off = g_off.invoke({"messages": [HumanMessage(content="x")]})
    o_on = g_on.invoke({"messages": [HumanMessage(content="x")]})
    # Then
    assert o_off["output"].completion_status == "max_iterations"
    assert o_on["output"].completion_status == "max_iterations"
    assert spy_off.invocations == spy_on.invocations
    # Clean: n/a


def test_reflection_skipped_on_error() -> None:
    """BR-006: error exit does not add a reflection delegation."""
    # Given
    cfg_off = _react_cfg(tools=(_exploding_tool,), max_react_iterations=5)
    cfg_on = _react_cfg(
        tools=(_exploding_tool,),
        max_react_iterations=5,
        reflection_instructions="Reflect",
    )
    spy_off = _ReactModelSpy(_AlwaysToolCallModel("_exploding_tool"))
    spy_on = _ReactModelSpy(_AlwaysToolCallModel("_exploding_tool"))
    g_off = build_react_graph(cfg_off, spy_off, cfg_off.tools)
    g_on = build_react_graph(cfg_on, spy_on, cfg_on.tools)
    # When
    o_off = g_off.invoke({"messages": [HumanMessage(content="x")]})
    o_on = g_on.invoke({"messages": [HumanMessage(content="x")]})
    # Then
    assert o_off["output"].completion_status == "error"
    assert o_on["output"].completion_status == "error"
    assert spy_off.invocations == spy_on.invocations
    # Clean: n/a


def test_reflection_raises_yields_error_status() -> None:
    """Reflection LLM error → error status and empty text (no primary fallback)."""
    # Given
    inner = _FirstOkSecondRaises()
    spy = _MinimalModelSpy(inner)
    cfg = _minimal_cfg(reflection_instructions="Critique the draft.")
    g = build_minimal_graph(cfg, spy)
    # When
    out = g.invoke({"messages": [HumanMessage(content="q")]})
    # Then
    assert spy.invocations == 2
    assert out["output"].completion_status == "error"
    assert out["output"].text == ""
    # Clean: n/a
