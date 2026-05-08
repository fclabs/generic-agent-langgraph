"""Optional reflection step after primary success (FR-010, BR-006)."""

from __future__ import annotations

import logging
from typing import Any, Mapping, cast

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import Runnable
from langgraph.graph import END, StateGraph

from generic_agent.config import AgentConfig
from generic_agent.logging_config import get_logger
from generic_agent.output import AgentOutput

logger = get_logger("graphs.reflection")

REFLECT_NODE = "reflect"


def reflection_exit_target(config: AgentConfig, state: Mapping[str, Any]) -> Any:
    """Route key when primary phase has set ``output``: reflection or terminal END.

    Used by the ReAct graph's conditional edges when ``output`` is not ``None``.
    """
    out = state.get("output")
    if (
        config.reflection_instructions is not None
        and out is not None
        and out.completion_status == "success"
    ):
        return REFLECT_NODE
    return END


def maybe_add_reflection(
    graph: StateGraph[Any],
    config: AgentConfig,
    model: Runnable,
    *,
    minimal_post_node: str | None = None,
) -> None:
    """Register optional reflection and wire edges for minimal and/or ReAct graphs.

    When ``config.reflection_instructions`` is ``None``, reflection is disabled. For
    **minimal** mode, pass ``minimal_post_node`` (the primary node name): this adds
    an edge from that node to ``END``. When instructions are set, adds a ``reflect``
    node and routes from ``minimal_post_node`` to ``reflect`` only if
    ``output.completion_status == "success"`` (**BR-006**); ``max_iterations`` and
    ``error`` outcomes go straight to ``END``.

    For **ReAct**, call without ``minimal_post_node``. This only adds the ``reflect``
    node when instructions are set; the builder must route finished primary states
    with :func:`reflection_exit_target` so successful runs reach ``reflect`` while
    ``max_iterations`` and ``error`` go to ``END`` without an extra model call.

    **Reflection prompt**: a ``SystemMessage`` carries ``reflection_instructions``; a
    ``HumanMessage`` carries the provisional primary assistant text. On success the
    final ``output.text`` is the reflection model's normalized string;
    ``completion_status`` remains ``success``. If the reflection ``invoke`` raises,
    the graph returns ``completion_status="error"`` and ``text=""`` with no fallback to
    the primary text (**BR-006** / **BR-004** intent; structured Runnable output).
    """
    if config.reflection_instructions is None:
        if minimal_post_node is not None:
            graph.add_edge(minimal_post_node, END)
        return

    ri = config.reflection_instructions

    def _reflect(state: Mapping[str, Any]) -> dict[str, AgentOutput]:
        from generic_agent.graphs.minimal import _assistant_text as _atxt

        out = state.get("output")
        if out is None or out.completion_status != "success":
            return {}
        provisional = out.text
        messages: list[BaseMessage] = [
            SystemMessage(content=ri),
            HumanMessage(content=provisional),
        ]
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "reflect: 2 messages (instruction + provisional; "
                "bodies redacted; BR-007)"
            )
        try:
            ai_message = cast(BaseMessage, model.invoke(messages))
            return {
                "output": AgentOutput(
                    text=_atxt(ai_message),
                    completion_status="success",
                )
            }
        except Exception as exc:
            return {
                "output": AgentOutput(
                    text="",
                    completion_status="error",
                    errors=(exc,),
                )
            }

    graph.add_node(REFLECT_NODE, _reflect)
    graph.add_edge(REFLECT_NODE, END)

    if minimal_post_node is not None:

        def _route_after_minimal_primary(state: Mapping[str, Any]) -> Any:
            out = state.get("output")
            if (
                out is not None
                and out.completion_status == "success"
            ):
                return REFLECT_NODE
            return END

        graph.add_conditional_edges(
            minimal_post_node,
            _route_after_minimal_primary,
            {REFLECT_NODE: REFLECT_NODE, END: END},
        )
