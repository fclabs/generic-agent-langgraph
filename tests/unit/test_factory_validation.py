"""Factory and AgentConfig validation.

VC-001, VC-008, VC-011, VC-023, VC-027, VC-029, VC-030.
"""

from __future__ import annotations

from typing import Any

import pytest

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


def _minimal_base(**kwargs: Any) -> AgentConfig:
    params: dict[str, Any] = {
        "agent_mode": "minimal",
        "role_persona": "You are a helpful assistant.",
    }
    params.update(kwargs)
    return AgentConfig(**params)


def test_vc001_factory_role_required() -> None:
    """VC-001: whitespace-only role_persona → ValueError naming ``role_persona``."""
    # Given
    config = _minimal_base(role_persona="   \n")
    stub = object()
    # When / Then
    with pytest.raises(ValueError, match="role_persona"):
        create_agent(config, stub)
    # Clean: n/a


def test_vc011_reflection_whitespace_only() -> None:
    """VC-011: non-None reflection_instructions that strip empty are rejected."""
    # Given
    config = _minimal_base(reflection_instructions=" \t\n")
    # When / Then
    with pytest.raises(ValueError, match="reflection_instructions"):
        create_agent(config, object())
    # Clean: n/a


def test_vc023_react_requires_tools() -> None:
    """VC-023: react mode with empty tools raises ValueError naming tools."""
    # Given
    config = AgentConfig(agent_mode="react", role_persona="R", tools=())
    # When / Then
    with pytest.raises(ValueError, match="tools"):
        create_agent(config, object())
    # Clean: n/a


def test_vc027_minimal_rejects_tools() -> None:
    """VC-027: minimal mode with non-empty tools raises ValueError naming tools."""

    def dummy_tool() -> None:
        return None

    # Given
    config = _minimal_base(tools=[dummy_tool])
    # When / Then
    with pytest.raises(ValueError, match="tools"):
        create_agent(config, object())
    # Clean: n/a


@pytest.mark.parametrize("bad_max", [0, -1, 501])
def test_vc029_react_max_iterations_bounds(bad_max: int) -> None:
    """VC-029: react mode rejects max_react_iterations outside [1, 500]."""
    # Given
    def t() -> None:
        return None

    config = AgentConfig(
        agent_mode="react",
        role_persona="R",
        tools=[t],
        max_react_iterations=bad_max,
    )
    # When / Then
    with pytest.raises(ValueError, match="max_react_iterations"):
        create_agent(config, object())
    # Clean: n/a


def test_vc030_minimal_rejects_explicit_max_iterations() -> None:
    """VC-030: minimal mode rejects any explicit max_react_iterations."""
    # Given
    config = _minimal_base(max_react_iterations=50)
    # When / Then
    with pytest.raises(ValueError, match="max_react_iterations"):
        create_agent(config, object())
    # Clean: n/a


def test_vc008_factory_returns_runnable_semantics() -> None:
    """VC-008: successful factory returns object with invoke and ainvoke."""
    # Given
    class StubModel:
        def invoke(self, messages: object) -> object:
            return object()

        async def ainvoke(self, messages: object) -> object:
            return object()

    config = _minimal_base()
    # When
    runnable = create_agent(config, StubModel())
    # Then
    assert callable(getattr(runnable, "invoke", None))
    assert callable(getattr(runnable, "ainvoke", None))
    # Clean: n/a


def test_factory_tools_override_merges_before_validation() -> None:
    """Optional ``tools`` override is validated (empty list triggers react error)."""
    # Given
    def t() -> None:
        return None

    config = AgentConfig(agent_mode="react", role_persona="R", tools=[t])
    # When / Then: override to empty triggers VC-023
    with pytest.raises(ValueError, match="tools"):
        create_agent(config, object(), tools=[])
