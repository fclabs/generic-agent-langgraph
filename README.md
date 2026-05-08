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

Run the offline test suite. Real-LLM tests under `tests/integration_real` are
ignored during default collection unless `GENERIC_AGENT_REAL_LLM=1` is set:

```bash
uv run pytest
```

### Running Real-LLM Tests

Real-LLM tests call provider APIs and can incur cost. Run them intentionally,
preferably one file at a time, with provider-side spend limits or a low-quota key.

Install provider adapters:

```bash
uv sync --group integration
```

Required environment:

```bash
export GENERIC_AGENT_REAL_LLM=1
export GENERIC_AGENT_PROVIDER=openai        # openai or anthropic
export GENERIC_AGENT_MODEL=gpt-4o-mini      # choose an available chat model
export GENERIC_AGENT_API_KEY=...            # or OPENAI_API_KEY / ANTHROPIC_API_KEY
```

Optional environment:

- `GENERIC_AGENT_TEMPERATURE` defaults to `0`.
- `GENERIC_AGENT_BASE_URL` is passed to the OpenAI adapter for compatible endpoints.

Run a scenario:

```bash
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_minimal.py
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_react.py
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_reflection.py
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

## Factory parameters

Use `create_agent(config, model, tools=None)` from `generic_agent.factory` to obtain a compiled LangGraph `Runnable` (see `AgentConfig` in `generic_agent.config`).

| Concern | Rule |
| --- | --- |
| `agent_mode` | `"minimal"` — single LLM step, no tool nodes. `"react"` — LangGraph tool loop with `max_react_iterations` cap (see **ReAct mode** below). |
| `tools` | **Minimal:** must be empty (or omitted / only empty override). **ReAct:** must be non-empty. Optional `tools=` argument replaces `config.tools` before validation. |
| `max_react_iterations` | **ReAct:** `None` uses the documented default (50) when the ReAct graph exists; if set, must be between **1** and **500** inclusive. **Minimal:** must be `None` or omitted — any explicit integer is rejected. |
| `reflection_instructions` | `None` means reflection is off. If not `None`, the value must be non-empty after stripping (whitespace-only strings are rejected). |
| Prompt fields | Same as `PromptConfig`: `role_persona` (required, non-empty after strip), optional sections, and `template_mode` (`xml` or `markdown`). |

Validation failures raise `ValueError` whose message names the offending field (for example `role_persona`, `tools`, `max_react_iterations`, `reflection_instructions`).

**Runnable I/O:** invoke with `{"messages": [...]}` using LangChain message types (`SystemMessage`, `HumanMessage`, `AIMessage`, `BaseMessage`). The minimal graph prepends the assembled prompt as a `SystemMessage` at index 0 (replacing any existing system message there). The returned state includes `output` with `text` and `completion_status` (`success`, `max_iterations`, or `error`).

### ReAct mode

When `agent_mode="react"`, `create_agent` builds a compiled graph with an **agent** node (model + `bind_tools`) and a **tools** node. The assembled prompt is merged into a `SystemMessage` at index 0 on every model call, same as minimal mode. Register tools as LangChain `BaseTool` instances or plain callables (wrapped internally).

Example:

```python
from langchain_core.tools import tool
from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent

@tool
def get_answer() -> str:
    """Return a fixed answer."""
    return "42"

config = AgentConfig(
    agent_mode="react",
    role_persona="You are a helpful assistant.",
    tools=(get_answer,),
    max_react_iterations=20,  # optional; default 50 when omitted
)
agent = create_agent(config, model, tools=None)
```

**Termination (`output.completion_status`):**

| Status | Meaning |
| --- | --- |
| `success` | Model returned a final assistant message without further tool calls. |
| `max_iterations` | The model still requested tools after the configured number of LLM rounds (see `max_react_iterations`). |
| `error` | The model raised, a tool raised during execution, an unknown tool was requested, or the reflection step raised. |

### Reflection

When `reflection_instructions` is a non-`None` string (non-empty after strip — see factory validation), the compiled graph may run **one** extra model call after the primary phase **only** if `output.completion_status` is already `"success"` (**BR-006**). The reflection prompt is a `SystemMessage` with the instructions and a `HumanMessage` with the provisional primary assistant text; the Runnable’s final `output.text` is the reflection model’s reply, still with `completion_status="success"` if that call succeeds.

Reflection **does not** run when the primary phase ends with `"max_iterations"` (ReAct) or `"error"`. If the reflection call raises, the run finishes with `completion_status="error"`, `text=""`, and no silent fallback to the primary answer (**BR-006**).

### Logging

Library loggers live under the `generic_agent` namespace (see `generic_agent.logging_config`). **BR-007**: at **INFO** and below, logs must not include full assembled prompts, raw tool arguments, or model response bodies—only safe metadata (counts, static labels) is appropriate. **DEBUG** messages that could relate to message bodies are guarded with `isEnabledFor(DEBUG)` and are documented as redacted; turn DEBUG on only in controlled environments.

### Benchmarks

Minimal-mode orchestration overhead (no network) is checked by `benchmarks/bench_minimal.py` against **NFR-003**; methodology and the declared CI runner class are described in `benchmarks/README.md`.
