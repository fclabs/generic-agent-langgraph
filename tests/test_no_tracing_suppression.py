"""VC-102: static guardrail — src/generic_agent/ must not suppress LangSmith tracing."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

# Canonical banned patterns per spec VC-102.
# Each entry is (label, regex_pattern).
# Comment-only lines are excluded before matching.
_BANNED: list[tuple[str, str]] = [
    (
        "set_tracing_disabled(",
        r"set_tracing_disabled\s*\(",
    ),
    (
        "tracing_enabled(False)",
        r"tracing_enabled\s*\(\s*False\s*\)",
    ),
    (
        'LANGCHAIN_TRACING_V2 assigned to "false" or ""',
        r"""LANGCHAIN_TRACING_V2['"]\s*\]\s*=\s*['"](?:false|)['"]"""
        r"""|os\.environ\.(?:__setitem__|update)\s*\([^)]*LANGCHAIN_TRACING_V2[^)]*(?:false|)[^)]*\)""",
    ),
    (
        'LANGSMITH_TRACING assigned to "false" or ""',
        r"""LANGSMITH_TRACING['"]\s*\]\s*=\s*['"](?:false|)['"]"""
        r"""|os\.environ\.(?:__setitem__|update)\s*\([^)]*LANGSMITH_TRACING[^)]*(?:false|)[^)]*\)""",
    ),
    (
        "LangSmithClient( … hide_outputs=True",
        r"hide_outputs\s*=\s*True",
    ),
    (
        "LangSmithClient( … hide_inputs=True",
        r"hide_inputs\s*=\s*True",
    ),
]

_SRC_ROOT = Path(__file__).parent.parent / "src" / "generic_agent"


def _non_comment_lines(source: str) -> str:
    """Return source with pure-comment lines replaced by blank lines."""
    lines = source.splitlines()
    cleaned = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("#"):
            cleaned.append("")
        else:
            cleaned.append(line)
    return "\n".join(cleaned)


def _collect_py_files() -> list[Path]:
    return sorted(_SRC_ROOT.rglob("*.py"))


@pytest.mark.parametrize("pattern_label,pattern", _BANNED, ids=[b[0] for b in _BANNED])
def test_no_tracing_suppression(pattern_label: str, pattern: str) -> None:
    """Fail if any library source file contains a tracing-suppression pattern."""
    violations: list[str] = []
    compiled = re.compile(pattern)
    for path in _collect_py_files():
        source = path.read_text(encoding="utf-8")
        cleaned = _non_comment_lines(source)
        for lineno, line in enumerate(cleaned.splitlines(), start=1):
            if compiled.search(line):
                violations.append(f"{path.relative_to(_SRC_ROOT.parent.parent)}:{lineno}: {line.strip()}")

    assert not violations, (
        f"Banned tracing-suppression pattern {pattern_label!r} found in library sources:\n"
        + "\n".join(violations)
    )
