# generic_agent

`generic_agent` is a Python library that will expose a LangGraph-based factory returning a compiled LangChain `Runnable` graph for minimal, ReAct tool-loop, and optional reflection agent modes. This repository is under active development; the public API is introduced in later milestones.

## Install

From the repository root, using [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

To include development tools (pytest, ruff):

```bash
uv sync --all-groups
```

## Tests

Run the offline test suite (real-LLM tests are opt-in and excluded by default):

```bash
uv run pytest
```

To run tests marked `real_llm`, set `GENERIC_AGENT_REAL_LLM` and override default marker selection, for example:

```bash
GENERIC_AGENT_REAL_LLM=1 uv run pytest -m real_llm -o addopts=
```

## Prompt configuration

`PromptConfig` (in `generic_agent.prompt`) holds the logical sections used to build a system prompt string:

| Field | Purpose |
| --- | --- |
| `role_persona` | Required. Persona / role text (must be non-empty after strip). |
| `context_background` | Optional background or domain context. |
| `instructions_task` | Optional task or instruction text. |
| `rules_constraints` | Optional rules and constraints. |
| `output_format` | Optional output format specification. |
| `examples` | Optional examples. |
| `template_mode` | `"xml"` or `"markdown"` — how sections are serialized. |

Optional fields that are `None` or whitespace-only are omitted from the output (BR-002).

**XML** (`template_mode="xml"`): present sections only, in order, as elements:

| Field | XML element |
| --- | --- |
| `role_persona` | `<role>` |
| `context_background` | `<context>` |
| `instructions_task` | `<instructions>` |
| `rules_constraints` | `<rules>` |
| `output_format` | `<output_format>` |
| `examples` | `<examples>` |

**Markdown** (`template_mode="markdown"`): present sections only, in the same order, as `## Role`, `## Context`, `## Instructions`, `## Rules`, `## Output Format`, and `## Examples`, with a blank line between sections.

Use `assemble(config)` to produce the final string.
