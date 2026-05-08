"""Public factory for compiled agent Runnables (FR-011)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Sequence

from langchain_core.runnables import Runnable

from generic_agent.config import AgentConfig
from generic_agent.graphs.minimal import build_minimal_graph
from generic_agent.graphs.react import build_react_graph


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
        sequence on ``config`` for validation and for mode-specific graphs.
        Pairing rules:

        * ``agent_mode=\"minimal\"`` — tools must be empty after merge.
        * ``agent_mode=\"react\"`` — tools must be non-empty after merge
          (tool-loop graph).

    **Validation** (all ``ValueError``, message names the field)

    * ``role_persona`` empty after strip (same rule as ``prompt.PromptConfig``).
    * ``reflection_instructions`` not ``None`` but whitespace-only.
    * ``agent_mode=\"react\"`` with empty ``tools``.
    * ``agent_mode=\"minimal\"`` with non-empty ``tools``.
    * ``agent_mode=\"react\"`` with ``max_react_iterations`` set outside ``[1, 500]``.
    * ``agent_mode=\"minimal\"`` with ``max_react_iterations`` not ``None``.

    **Runnable I/O**

    * **Input:** state dict with a ``messages`` key: a list of LangChain
      ``BaseMessage`` instances (``SystemMessage``, ``HumanMessage``, ``AIMessage``,
      etc.). The graph merges the assembled prompt into ``SystemMessage`` at index
      ``0``, replacing any existing system message there (**FR-009**).
    * **Output:** result state includes ``output`` as
      :class:`generic_agent.output.AgentOutput` (``text``, ``completion_status``,
      optional ``errors``).

    **Concurrency (NFR-007)**

    Concurrent ``invoke`` / ``ainvoke`` on the **same** compiled Runnable instance
    is **not** guaranteed safe. Callers must **serialize** per-instance calls or use
    **separate** compiled graphs for parallel work.

    **Returns**

    A compiled graph exposing ``invoke`` / ``ainvoke`` (and other Runnable methods
    supported by LangGraph). The result state includes an ``output`` key with
    :class:`generic_agent.output.AgentOutput` for ``minimal`` and ``react`` modes.

    **Raises**

    ``ValueError``
        If ``agent_mode`` is not ``minimal`` or ``react``.
    """
    cfg = replace(config, tools=tuple(tools)) if tools is not None else config
    cfg.validate()
    if cfg.agent_mode == "minimal":
        return build_minimal_graph(cfg, model)
    if cfg.agent_mode == "react":
        return build_react_graph(cfg, model, cfg.tools)
    raise ValueError(f"agent_mode: unsupported value {cfg.agent_mode!r}")
