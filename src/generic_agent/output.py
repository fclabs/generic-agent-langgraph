"""Runnable output shape for agent graphs (FR-008)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CompletionStatus = Literal["success", "max_iterations", "error"]


@dataclass
class AgentOutput:
    """Result of invoking a compiled agent Runnable (minimal / ReAct / reflection).

    **``completion_status``** — normative vocabulary (FR-008):

    - ``\"success\"`` — normal completion; primary phase and reflection (if run)
      succeeded. Applies to ``minimal`` and ``react``.
    - ``\"max_iterations\"`` — ReAct iteration cap reached before a terminal assistant
      message without further tool calls. **``react`` only.**
    - ``\"error\"`` — model/provider failure (BR-004), tool failure (BR-001),
      unknown tool, or reflection error (BR-006). Applies to ``minimal`` and
      ``react``.

    **``text``** — final assistant-visible string; ``\"\"`` when the model returns no
    textual content (FR-017), never ``None``.

    **``errors``** — on ``completion_status=\"error\"``, surfaces original
    exception(s) without re-raising from the Runnable (**BR-004**).
    """

    text: str
    completion_status: CompletionStatus
    errors: tuple[BaseException, ...] | None = None
