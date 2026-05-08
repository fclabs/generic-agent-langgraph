"""Runnable output shape for agent graphs (FR-008)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CompletionStatus = Literal["success", "max_iterations", "error"]


@dataclass
class AgentOutput:
    """Result of invoking a compiled agent Runnable (minimal / ReAct / reflection).

    ``completion_status`` uses the normative vocabulary from the spec: ``success``,
    ``max_iterations`` (ReAct only), or ``error`` (model/provider failure per
    BR-004, tool failure, etc.).

    ``text`` is the final assistant-visible string; it is the empty string when the
    model returns no textual content (FR-017), never ``None``.

    ``errors`` is set on ``completion_status="error"`` to surface the original
    exception(s) without re-raising from the Runnable (**BR-004**).
    """

    text: str
    completion_status: CompletionStatus
    errors: tuple[BaseException, ...] | None = None
