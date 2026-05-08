"""Unit tests for prompt assembly (VC-001, VC-002, VC-003, VC-010; VC-011 role-only)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from generic_agent.prompt import PromptConfig, assemble


@pytest.mark.parametrize("bad_role", ["", "   ", "\n", "\t  \n"])
def test_role_required(bad_role: str) -> None:
    """VC-001: invalid role_persona raises ValueError naming the field."""
    # Given: invalid role_persona
    # When / Then
    with pytest.raises(ValueError, match="role_persona"):
        PromptConfig(role_persona=bad_role)
    # Clean: n/a


def test_xml_all_sections() -> None:
    """VC-002: XML emits six canonical elements in order; no absent placeholders."""
    # Given: full config with all sections populated
    config = PromptConfig(
        role_persona="R",
        context_background="C",
        instructions_task="I",
        rules_constraints="Ru",
        output_format="O",
        examples="E",
        template_mode="xml",
    )
    # When
    xml = assemble(config)
    # Then
    root = ET.fromstring(f"<root>{xml}</root>")
    children = list(root)
    assert [c.tag for c in children] == [
        "role",
        "context",
        "instructions",
        "rules",
        "output_format",
        "examples",
    ]
    assert [c.text for c in children] == ["R", "C", "I", "Ru", "O", "E"]
    # Clean: n/a


def test_markdown_role_and_instructions() -> None:
    """VC-003: Markdown shows Role and Instructions; absent headings omitted."""
    # Given: only role and instructions
    config = PromptConfig(
        role_persona="I am the role",
        instructions_task="Do the task",
        template_mode="markdown",
    )
    # When
    md = assemble(config)
    # Then
    assert "## Role" in md
    assert "## Instructions" in md
    for absent in ("## Context", "## Rules", "## Output Format", "## Examples"):
        assert absent not in md
    # Clean: n/a


def test_mode_parity() -> None:
    """VC-010: same instructions_task text appears in both XML and Markdown outputs."""
    # Given: identical semantic content, different template modes
    instruction = "Unique instruction text for parity."
    base = {
        "role_persona": "R",
        "instructions_task": instruction,
    }
    # When
    xml_out = assemble(PromptConfig(**base, template_mode="xml"))
    md_out = assemble(PromptConfig(**base, template_mode="markdown"))
    # Then
    assert instruction in xml_out
    assert instruction in md_out
    # Clean: n/a


def test_vc011_partial_role_validation_only() -> None:
    """VC-011 (partial): role validated here; reflection on AgentConfig in iter 3."""
    # Given: whitespace-only role (analogous to future reflection strip check)
    # When / Then
    with pytest.raises(ValueError, match="role_persona"):
        PromptConfig(role_persona=" \t ")
    # Clean: n/a
