"""ReAct graph: tool loop, iteration cap, structured completion (FR-007, FR-008)."""

from __future__ import annotations

import logging
from typing import Annotated, Any, Sequence, TypedDict, cast

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import NotRequired

from generic_agent.config import AgentConfig
from generic_agent.graphs.minimal import _assistant_text, _merge_system_channel
from generic_agent.graphs.reflection import (
    REFLECT_NODE,
    maybe_add_reflection,
    reflection_exit_target,
)
from generic_agent.logging_config import get_logger
from generic_agent.output import AgentOutput
from generic_agent.prompt import assemble

logger = get_logger("graphs.react")


class _ReActState(TypedDict):
    """State: messages, optional ``AgentOutput``, and completed LLM round count."""

    messages: Annotated[list[BaseMessage], add_messages]
    output: NotRequired[AgentOutput]
    react_round: NotRequired[int]


def _max_react_cap(config: AgentConfig) -> int:
    """Effective iteration cap (spec default 50 when unset)."""
    if config.max_react_iterations is not None:
        return config.max_react_iterations
    return 50


def _tools_by_name(tools: Sequence[Any]) -> dict[str, BaseTool]:
    """Normalize caller tools to LangChain ``BaseTool`` instances by name."""
    out: dict[str, BaseTool] = {}
    for item in tools:
        tool_obj: BaseTool
        if isinstance(item, BaseTool):
            tool_obj = item
        else:
            tool_obj = StructuredTool.from_function(cast(Any, item))
        out[tool_obj.name] = tool_obj
    return out


def _dispatch_tool_calls(
    state: _ReActState,
    tools_by_name: dict[str, BaseTool],
) -> dict[str, Any]:
    """Execute tool calls on the last ``AIMessage``; errors become ``AgentOutput``."""
    messages = state["messages"]
    last = messages[-1]
    if not isinstance(last, AIMessage) or not last.tool_calls:
        return {}

    tool_messages: list[ToolMessage] = []
    for tc in last.tool_calls:
        name = tc["name"]
        if name not in tools_by_name:
            return {
                "output": AgentOutput(
                    text="",
                    completion_status="error",
                    errors=(KeyError(name),),
                ),
            }
        args = tc.get("args") or {}
        try:
            result = tools_by_name[name].invoke(args)
        except Exception as exc:
            return {
                "output": AgentOutput(
                    text="",
                    completion_status="error",
                    errors=(exc,),
                )
            }
        content = result if isinstance(result, str) else str(result)
        tool_messages.append(
            ToolMessage(
                content=content,
                tool_call_id=str(tc.get("id", "")),
            )
        )
    return {"messages": tool_messages}


def build_react_graph(
    config: AgentConfig,
    model: Runnable,
    tools: Any,
) -> Runnable:
    """Compile a ReAct tool-loop graph with explicit termination semantics.

    **Input**: dict with ``messages`` — LangChain ``BaseMessage`` list. The assembled
    prompt is merged into a ``SystemMessage`` at index 0 for every model call (same
    contract as :func:`generic_agent.graphs.minimal.build_minimal_graph` — FR-009).

    **Output state**: ``messages`` includes assistant and tool messages from the loop;
    ``output`` is an :class:`generic_agent.output.AgentOutput`.

    **Tool contract**: ``tools`` is passed to ``model.bind_tools(...)`` and executed
    via LangChain :class:`~langchain_core.tools.BaseTool` (plain callables are wrapped
    with :class:`~langchain_core.tools.StructuredTool`). This module does not read
    provider credentials (FR-007).

    **Termination**

    * ``completion_status="success"`` — the model returns an assistant message with no
      further tool calls (terminal answer). ``text`` is normalized to ``""`` if content
      is empty or missing (FR-017).
    * ``completion_status="max_iterations"`` — after a model turn that still requests
      tools, the number of completed LLM rounds reaches ``max_react_iterations`` (or the
      default 50 when the field is ``None``). Reflection does not run on this path
      (BR-006).
    * ``completion_status="error"`` — the model invocation raises, or a tool raises
      during execution (BR-001, BR-004). Exceptions are not re-raised from the Runnable;
      the graph returns structured output with ``text=""`` (same pattern as minimal
      mode).

    **Iteration counting**: each successful model invocation increments an internal
    round counter. If the model emits tool calls and the new round count is greater than
    or equal to the cap, the run ends with ``max_iterations`` without executing tools
    for that round.
    """
    system_text = assemble(config.to_prompt_config())
    tools_list = list(tools)
    tools_map = _tools_by_name(tools_list)
    max_cap = _max_react_cap(config)
    model_with_tools = model.bind_tools(tools_list)

    def _call_model(state: _ReActState) -> dict[str, Any]:
        raw_messages = state["messages"]
        merged = _merge_system_channel(raw_messages, system_text)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "agent: %d messages after system merge (bodies redacted; BR-007)",
                len(merged),
            )
        prev_round = state.get("react_round", 0)
        try:
            ai_message = cast(BaseMessage, model_with_tools.invoke(merged))
        except Exception as exc:
            return {
                "output": AgentOutput(
                    text="",
                    completion_status="error",
                    errors=(exc,),
                ),
            }

        if not isinstance(ai_message, AIMessage):
            return {
                "messages": [ai_message],
                "react_round": prev_round + 1,
                "output": AgentOutput(
                    text=_assistant_text(ai_message),
                    completion_status="success",
                ),
            }

        new_round = prev_round + 1
        has_tools = bool(ai_message.tool_calls)

        if not has_tools:
            return {
                "messages": [ai_message],
                "react_round": new_round,
                "output": AgentOutput(
                    text=_assistant_text(ai_message),
                    completion_status="success",
                ),
            }

        if new_round >= max_cap:
            return {
                "messages": [ai_message],
                "react_round": new_round,
                "output": AgentOutput(
                    text=_assistant_text(ai_message),
                    completion_status="max_iterations",
                ),
            }

        return {
            "messages": [ai_message],
            "react_round": new_round,
        }

    def _run_tools(state: _ReActState) -> dict[str, Any]:
        return _dispatch_tool_calls(state, tools_map)

    def _route_after_model(state: _ReActState) -> Any:
        if state.get("output") is None:
            return "tools"
        return reflection_exit_target(config, state)

    def _route_after_tools(state: _ReActState) -> Any:
        if state.get("output") is None:
            return "agent"
        return reflection_exit_target(config, state)

    _agent_branch: dict[Any, Any] = {"tools": "tools", END: END}
    _tools_branch: dict[Any, Any] = {"agent": "agent", END: END}
    if config.reflection_instructions is not None:
        _agent_branch[REFLECT_NODE] = REFLECT_NODE
        _tools_branch[REFLECT_NODE] = REFLECT_NODE

    graph: StateGraph = StateGraph(_ReActState)
    graph.add_node("agent", _call_model)
    graph.add_node("tools", _run_tools)
    maybe_add_reflection(graph, config, model)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        _route_after_model,
        _agent_branch,
    )
    graph.add_conditional_edges(
        "tools",
        _route_after_tools,
        _tools_branch,
    )
    return graph.compile()
