"""Prompt section assembly for XML and Markdown template modes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from xml.sax.saxutils import escape

TemplateMode = Literal["xml", "markdown"]

# Canonical section order (BR-002): role, then optional fields in this sequence.
_SECTION_KEYS = (
    "role",
    "context",
    "instructions",
    "rules",
    "output_format",
    "examples",
)

_XML_TAGS = {
    "role": "role",
    "context": "context",
    "instructions": "instructions",
    "rules": "rules",
    "output_format": "output_format",
    "examples": "examples",
}

_MARKDOWN_HEADINGS = {
    "role": "Role",
    "context": "Context",
    "instructions": "Instructions",
    "rules": "Rules",
    "output_format": "Output Format",
    "examples": "Examples",
}


@dataclass
class PromptConfig:
    """Configuration for assembling a system prompt from logical sections.

    **Fields** (see README *Prompt configuration*):

    - ``role_persona`` — required; non-empty after strip (FR-002).
    - ``context_background``, ``instructions_task``, ``rules_constraints``,
      ``output_format``, ``examples`` — optional; omitted from output when
      ``None`` or whitespace-only (BR-002).
    - ``template_mode`` — ``\"xml\"`` or ``\"markdown\"``; section boundaries per
      FR-003 (XML element names vs ``##`` headings); see :func:`assemble`.

    Serialized order when present: role → context → instructions → rules →
    output format → examples.
    """

    role_persona: str
    context_background: str | None = None
    instructions_task: str | None = None
    rules_constraints: str | None = None
    output_format: str | None = None
    examples: str | None = None
    template_mode: TemplateMode = "xml"

    def __post_init__(self) -> None:
        if not self.role_persona.strip():
            raise ValueError("role_persona")


def _section_active(value: str | None) -> bool:
    return value is not None and bool(value.strip())


def _sections_in_order(config: PromptConfig) -> list[tuple[str, str]]:
    """Return ``(section_key, text)`` pairs in canonical order; only active sections."""
    out: list[tuple[str, str]] = [("role", config.role_persona)]
    optional: dict[str, str | None] = {
        "context": config.context_background,
        "instructions": config.instructions_task,
        "rules": config.rules_constraints,
        "output_format": config.output_format,
        "examples": config.examples,
    }
    for key in _SECTION_KEYS[1:]:
        val = optional[key]
        if _section_active(val):
            out.append((key, val))
    return out


def assemble(config: PromptConfig) -> str:
    """Build one string from ``config`` using its ``template_mode``.

    **XML** (``template_mode="xml"``): concatenates only present sections as
    elements in order
    ``<role>``, ``<context>``, ``<instructions>``, ``<rules>``,
    ``<output_format>``, ``<examples>``. Text is XML-escaped. Absent optional
    sections are omitted (BR-002).

    **Markdown** (``template_mode="markdown"``): emits ``## Role``,
    ``## Context``, ``## Instructions``, ``## Rules``, ``## Output Format``,
    ``## Examples`` for present sections only, each as
    ``## <Title>\\n\\n<body>``, with a blank line between sections. Absent
    sections are omitted (BR-002).

    Section order is the same in both modes. ``config`` must satisfy
    :class:`PromptConfig` validation (non-empty ``role_persona``).
    """
    pairs = _sections_in_order(config)
    if config.template_mode == "xml":
        parts: list[str] = []
        for key, text in pairs:
            tag = _XML_TAGS[key]
            parts.append(f"<{tag}>{escape(text)}</{tag}>")
        return "".join(parts)
    if config.template_mode == "markdown":
        blocks: list[str] = []
        for key, text in pairs:
            heading = _MARKDOWN_HEADINGS[key]
            blocks.append(f"## {heading}\n\n{text}")
        return "\n\n".join(blocks)
    raise ValueError(f"unsupported template_mode: {config.template_mode!r}")
