"""Minimal-mode graph: single model call with SystemMessage channel.

Covers FR-006, FR-009, and FR-017.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any, Sequence, TypedDict, cast

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.runnables import Runnable
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import NotRequired

from generic_agent.config import AgentConfig
from generic_agent.graphs.reflection import maybe_add_reflection
from generic_agent.logging_config import get_logger
from generic_agent.output import AgentOutput
from generic_agent.prompt import assemble

logger = get_logger("graphs.minimal")


class _MinimalState(TypedDict):
    """Graph state: caller messages plus assembled output."""

    messages: Annotated[list[BaseMessage], add_messages]
    output: NotRequired[AgentOutput]


def _merge_system_channel(
    messages: Sequence[BaseMessage],
    system_text: str,
) -> list[BaseMessage]:
    """FR-009: ``SystemMessage`` at index 0 replaces an existing one there."""
    merged: list[BaseMessage] = list(messages)
    system_msg = SystemMessage(content=system_text)
    if merged and isinstance(merged[0], SystemMessage):
        merged[0] = system_msg
    else:
        merged.insert(0, system_msg)
    return merged


def _assistant_text(message: BaseMessage) -> str:
    """Normalize model message content to a string (FR-017: empty/None → ``\"\"``)."""
    if not isinstance(message, AIMessage):
        return ""
    content: Any = message.content
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                piece = block.get("text")
                parts.append("" if piece is None else str(piece))
        return "".join(parts)
    return str(content)


def build_minimal_graph(config: AgentConfig, model: Runnable) -> Runnable:
    """Compile a one-node graph; assembled prompt becomes the first ``SystemMessage``.

    **Input**: dict with ``messages`` — a list of LangChain ``BaseMessage`` values.

    **Output state**: same ``messages`` as input, plus ``output`` — an
    :class:`generic_agent.output.AgentOutput` with ``completion_status`` ``success``
    after a normal model return, or ``error`` with ``text=\"\"`` if the injected
    model raises (FR-008). Exceptions are not swallowed: the graph completes with
    the error status and empty text so the Runnable I/O contract stays structured.

    **Empty model text** (FR-017): ``output.text`` is ``\"\"`` when the model returns
    no usable string content; ``completion_status`` remains ``success`` if no
    exception occurred.

    **Reflection** (FR-010 / BR-006): when ``reflection_instructions`` is set on
    ``config``, a second model step may run after ``success``; see
    :func:`generic_agent.graphs.reflection.maybe_add_reflection`.

    Role and optional prompt sections appear only in the system message, not in
    ``HumanMessage`` turns (FR-009).
    """
    system_text = assemble(config.to_prompt_config())

    def _call_model(state: _MinimalState) -> dict[str, AgentOutput]:
        raw_messages = state["messages"]
        merged = _merge_system_channel(raw_messages, system_text)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "call_model: %d messages after system merge (bodies redacted; BR-007)",
                len(merged),
            )
        try:
            ai_message = cast(BaseMessage, model.invoke(merged))
            return {
                "output": AgentOutput(
                    text=_assistant_text(ai_message),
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

    graph: StateGraph = StateGraph(_MinimalState)
    graph.add_node("call_model", _call_model)
    graph.add_edge(START, "call_model")
    maybe_add_reflection(graph, config, model, minimal_post_node="call_model")
    return graph.compile()
