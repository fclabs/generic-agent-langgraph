"""Agent configuration and factory-time validation (FR-002, FR-015, FR-018, BR-005)."""

from __future__ import annotations

import warnings

from langchain_core._api.deprecation import LangChainPendingDeprecationWarning

# Suppress LangChain pending deprecation from LangGraph's default ``Reviver()`` until
# LangGraph passes explicit ``allowed_objects`` (jsonplus ``LC_REVIVER``).
warnings.filterwarnings(
    "ignore",
    message=r"The default value of `allowed_objects` will change",
    category=LangChainPendingDeprecationWarning,
)

from dataclasses import dataclass, field
from typing import Any, Literal, Sequence

from generic_agent.prompt import PromptConfig, TemplateMode

AgentMode = Literal["minimal", "react", "auto"]


@dataclass
class AgentConfig:
    """Configuration for building a LangGraph agent Runnable.

    **Fields** (see README *Factory parameters* for the full integration table):

    - ``agent_mode``: ``\"minimal\"``, ``\"react\"``, or ``\"auto\"`` (graph shape).
      Use ``\"auto\"`` to pick **minimal** when effective ``tools`` is empty after merge,
      and **react** when non-empty (:func:`generic_agent.factory.create_agent` resolves
      this before validation). Calling :meth:`validate` on ``\"auto\"`` raises
      ``ValueError`` naming ``agent_mode``.
    - Prompt sections: ``role_persona`` (required), ``context_background``,
      ``instructions_task``, ``rules_constraints``, ``output_format``, ``examples``,
      ``template_mode`` (``\"xml\"`` | ``\"markdown\"``) — same semantics as
      :class:`generic_agent.prompt.PromptConfig`.
    - ``tools``: sequence of LangChain tools or callables; validated with
      ``agent_mode`` (FR-015).
    - ``max_react_iterations``: ReAct cap; ``None`` → default **50**; **1–500** if
      set; must be ``None`` in minimal mode (FR-018).
    - ``reflection_instructions``: ``None`` off; otherwise non-empty after strip
      (BR-005).

    Prompt fields are validated via :class:`generic_agent.prompt.PromptConfig` inside
    :meth:`validate` (non-empty ``role_persona`` after strip — FR-002).

    **Agent mode and tools (FR-015)**:

    - ``minimal``: ``tools`` must be empty.
    - ``react``: ``tools`` must be non-empty (ReAct tool-loop graph in
      ``generic_agent.graphs.react``).

    **``max_react_iterations`` (FR-018)**:

    - ``react``: if set, must be in ``[1, 500]`` inclusive; ``None`` means use the
      documented default (50) when the ReAct graph is implemented.
    - ``minimal``: must be omitted or ``None``; any explicit integer is rejected.

    **``reflection_instructions`` (BR-005)**:

    - ``None`` disables reflection.
    - If not ``None``, the stripped string must be non-empty.

    Call :meth:`validate` before relying on this object, or use
    :func:`generic_agent.factory.create_agent`, which validates after applying the
    optional ``tools`` override.
    """

    agent_mode: AgentMode
    role_persona: str
    context_background: str | None = None
    instructions_task: str | None = None
    rules_constraints: str | None = None
    output_format: str | None = None
    examples: str | None = None
    template_mode: TemplateMode = "xml"
    tools: Sequence[Any] = field(default_factory=tuple)
    max_react_iterations: int | None = None
    reflection_instructions: str | None = None

    def __post_init__(self) -> None:
        self.tools = tuple(self.tools)

    def to_prompt_config(self) -> PromptConfig:
        """Build a :class:`PromptConfig` from the prompt fields on this object."""
        return PromptConfig(
            role_persona=self.role_persona,
            context_background=self.context_background,
            instructions_task=self.instructions_task,
            rules_constraints=self.rules_constraints,
            output_format=self.output_format,
            examples=self.examples,
            template_mode=self.template_mode,
        )

    def validate(self) -> None:
        """Raise ``ValueError`` naming the field if configuration is invalid."""
        # ``dataclasses.replace`` bypasses ``__post_init__``; keep ``tools`` normalized.
        self.tools = tuple(self.tools)
        if self.agent_mode == "auto":
            raise ValueError("agent_mode")
        # FR-002 / VC-001 — delegate to PromptConfig for role_persona message
        self.to_prompt_config()

        if (
            self.reflection_instructions is not None
            and not self.reflection_instructions.strip()
        ):
            raise ValueError("reflection_instructions")

        if self.agent_mode == "react":
            if len(self.tools) == 0:
                raise ValueError("tools")
            if self.max_react_iterations is not None and not (
                1 <= self.max_react_iterations <= 500
            ):
                raise ValueError("max_react_iterations")
        elif self.agent_mode == "minimal":
            if len(self.tools) > 0:
                raise ValueError("tools")
            if self.max_react_iterations is not None:
                raise ValueError("max_react_iterations")
