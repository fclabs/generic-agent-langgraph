"""Public factory for compiled agent Runnables (FR-011)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Sequence

from langchain_core.runnables import Runnable

from generic_agent.config import AgentConfig
from generic_agent.graphs.minimal import build_minimal_graph


def create_agent(
    config: AgentConfig,
    model: Runnable,
    tools: Sequence[Any] | None = None,
) -> Runnable:
    """Build and return a compiled LangGraph Runnable (``langchain_core``).

    **Parameters**

    ``config``
        Agent and prompt settings. Validated before any graph is built. Prompt fields
        follow :class:`generic_agent.prompt.PromptConfig`; see :class:`AgentConfig`.

    ``model``
        Injected chat model (or any :class:`~langchain_core.runnables.Runnable`) that
        accepts a list of LangChain messages and returns a message (typically
        ``AIMessage``) with string or structured content.

    ``tools``
        Optional override for ``config.tools``. When not ``None``, replaces the
        sequence on ``config`` for validation and for mode-specific graphs (ReAct in a
        later iteration). Pairing rules:

        * ``agent_mode=\"minimal\"`` — tools must be empty after merge.
        * ``agent_mode=\"react\"`` — tools must be non-empty after merge.

    **Validation** (all ``ValueError``, message names the field)

    * ``role_persona`` empty after strip (same rule as ``prompt.PromptConfig``).
    * ``reflection_instructions`` not ``None`` but whitespace-only.
    * ``agent_mode=\"react\"`` with empty ``tools``.
    * ``agent_mode=\"minimal\"`` with non-empty ``tools``.
    * ``agent_mode=\"react\"`` with ``max_react_iterations`` set outside ``[1, 500]``.
    * ``agent_mode=\"minimal\"`` with ``max_react_iterations`` not ``None``.

    **Returns**

    A compiled graph exposing ``invoke`` / ``ainvoke`` (and other Runnable methods
    supported by LangGraph). For ``agent_mode=\"minimal\"``, the result state includes
    an ``output`` key with :class:`generic_agent.output.AgentOutput`.

    **Raises**

    ``NotImplementedError``
        If ``agent_mode=\"react\"`` (ReAct graph is implemented in iteration 4).
    """
    cfg = replace(config, tools=tuple(tools)) if tools is not None else config
    cfg.validate()
    if cfg.agent_mode == "minimal":
        return build_minimal_graph(cfg, model)
    if cfg.agent_mode == "react":
        raise NotImplementedError(
            "agent_mode='react' is not implemented yet (iteration 4)"
        )
    raise ValueError(f"agent_mode: unsupported value {cfg.agent_mode!r}")
