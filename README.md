# generic_agent

`generic_agent` is a Python library that exposes a LangGraph-based factory returning a compiled LangChain **Runnable** for **minimal** (single LLM step), **ReAct** (tool loop with iteration cap), and optional **reflection** agent modes. Prompts are assembled from named sections in **XML** or **Markdown** (`template_mode`).

**Stack floors** (declared in packaging metadata): `langgraph >= 0.2`, `langchain-core >= 0.3` (compatible pair).

## Install

From the repository root, using [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

To include development tools (pytest, ruff, MkDocs):

```bash
uv sync --all-groups
```

## Documentation site (MkDocs)

Build the static docs site locally (same check as CI):

```bash
uv run mkdocs build --strict
```

Output is written to `site/`. Use `uv run mkdocs serve` for a local preview.

The **canonical integration guide** for service developers is this **README** (factory parameters, message schema, tools, status matrix, real-LLM tests, concurrency). The MkDocs site provides a short entry page under `docs/`.

## Tests

Run the default suite: unit tests, plus **`examples/`** tests (offline inspect checks and **`real_llm`** agent scenarios). Real-LLM tests under `tests/integration_real` are ignored during collection unless `GENERIC_AGENT_REAL_LLM=1` is set; example agent tests use the same opt-in marker and are **skipped** without it:

```bash
uv run pytest
```

### Running real-LLM tests

Real-LLM tests call provider APIs and can incur cost. Run them intentionally,
preferably one file at a time, with provider-side spend limits or a low-quota key.

Install dev dependencies (includes LangChain OpenAI and Anthropic adapters used by real-LLM tests):

```bash
uv sync --all-groups
```

Required environment:

```bash
export GENERIC_AGENT_REAL_LLM=1
export GENERIC_AGENT_PROVIDER=openai        # openai or anthropic
export GENERIC_AGENT_MODEL=gpt-4o-mini      # choose an available chat model
export OPENAI_API_KEY=...                   # native key for OpenAI
# For Anthropic: GENERIC_AGENT_PROVIDER=anthropic and ANTHROPIC_API_KEY=...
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

### LangSmith tracing

Every real-LLM test run **requires** LangSmith tracing to be active. Traces are mandatory — not optional — so that all live inference is attributable to a configured project. The `require_tracing` fixture in `tests/integration_real/conftest.py` enforces this at session setup and raises an ERROR before any model call if the variables are missing or misconfigured.

| Variable | Required | Purpose |
| --- | --- | --- |
| `LANGCHAIN_TRACING_V2` | Yes | Must be exactly `"true"` (lowercase) to activate LangChain → LangSmith trace export |
| `LANGCHAIN_API_KEY` | Yes | LangSmith ingestion credential ("tracing key") |
| `LANGCHAIN_PROJECT` | Yes | Logical project name in LangSmith; auto-created on first trace if absent |
| `LANGCHAIN_ENDPOINT` | No | Override LangSmith API base URL; omit to use the default SaaS endpoint |

Add these to the **same `.env` file** as your provider API key (`.env` is git-ignored; never commit real values):

```dotenv
# Provider credentials
OPENAI_API_KEY=sk-...          # or ANTHROPIC_API_KEY=...

# LangSmith tracing — required for GENERIC_AGENT_REAL_LLM=1 runs
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=generic-agent-dev
# LANGCHAIN_ENDPOINT=https://api.smith.langchain.com  # omit for default SaaS
```

After a successful `invoke`, the LangSmith UI for the configured project shows the run within ~120 seconds (NFR-100). Manual acceptance steps are documented in **VC-103** and **VC-104** in `specs/04-langsmith.md`.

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

### XML vs Markdown section selection

Set `template_mode` on `AgentConfig` / `PromptConfig`:

- **`"xml"`** (`template_mode="xml"`): present sections only, in order, as elements:

| Field | XML element |
| --- | --- |
| `role_persona` | `<role>` |
| `context_background` | `<context>` |
| `instructions_task` | `<instructions>` |
| `rules_constraints` | `<rules>` |
| `output_format` | `<output_format>` |
| `examples` | `<examples>` |

- **`"markdown"`** (`template_mode="markdown"`): present sections only, in the same order, as `## Role`, `## Context`, `## Instructions`, `## Rules`, `## Output Format`, and `## Examples`, with a blank line between sections.

Use `assemble(config)` from `generic_agent.prompt` to produce the final string.

## Factory parameters (`AgentConfig` + `create_agent`)

Use `create_agent(config, model, tools=None)` from `generic_agent.factory` to obtain a compiled LangGraph **Runnable**. `AgentConfig` (`generic_agent.config`) carries mode, prompt fields, tools, and limits.

| Field | Purpose |
| --- | --- |
| `agent_mode` | `"minimal"` — single LLM step, no tool nodes. `"react"` — LangGraph tool loop with `max_react_iterations` cap. `"auto"` — resolved to `"minimal"` when effective `tools` is empty, `"react"` when non-empty (after optional `tools=` override). Calling `AgentConfig.validate()` directly with `"auto"` raises `ValueError`; resolution happens inside `create_agent`. |
| `role_persona` | Required; non-empty after strip (same as `PromptConfig`). |
| `context_background` | Optional; merged into assembled prompt when set. |
| `instructions_task` | Optional. |
| `rules_constraints` | Optional. |
| `output_format` | Optional. |
| `examples` | Optional. |
| `template_mode` | `"xml"` or `"markdown"` (see above). |
| `tools` | Sequence of tools for ReAct; must be empty in minimal mode (see rules below). |
| `max_react_iterations` | ReAct only: `None` → default **50**; if set, must be **1–500** inclusive. Minimal: must be `None` or omitted. |
| `reflection_instructions` | `None` → reflection off. If not `None`, must be non-empty after strip. |

| Concern | Rule |
| --- | --- |
| `agent_mode` vs `tools` | **`minimal`:** `tools` must be empty (or omitted). **`react`:** `tools` must be non-empty after validation. **`auto`:** effective `tools` (after optional override) determines the resolved mode — empty → `minimal`, non-empty → `react` — then the same rules apply. Optional `tools=` argument to `create_agent` **replaces** `config.tools` before mode resolution and validation. |
| `max_react_iterations` | **ReAct:** `None` uses default **50**; otherwise **1–500**. **Minimal:** any explicit non-`None` value is rejected. |
| `reflection_instructions` | Whitespace-only strings are rejected when not `None`. |

Validation failures raise `ValueError` whose message names the offending field (for example `role_persona`, `tools`, `max_react_iterations`, `reflection_instructions`).

## Message schema and `SystemMessage` contract (FR-009)

- **Input:** invoke the Runnable with a state dict containing **`messages`**: a list of LangChain **`BaseMessage`** instances (typically `SystemMessage`, `HumanMessage`, `AIMessage`; ReAct graphs may include tool-related messages in the thread as produced by the loop).
- **System channel:** before each primary-phase model call, the graph merges the **assembled prompt** (from `assemble(to_prompt_config())`) into a single **`SystemMessage` at index 0** of the effective message list.
- **Replacement:** if the caller already placed a `SystemMessage` at index 0, that content is **replaced** by the assembled prompt (not appended). The effective list passed to the model is: **`[SystemMessage(assembled_prompt), …caller_human_and_ai_turns…]`** (see spec FR-009).
- **No hidden user text:** the graph does not duplicate `role_persona` into a `HumanMessage` or inject placeholder user content (FR-016); the model sees the system merge plus whatever turns the caller supplied (possibly none).

## Runnable output shape

The returned state includes **`output`**: an `AgentOutput` (`generic_agent.output`) with at least:

- **`text`**: final assistant-visible string; use `""` when the model returns no textual content (FR-017), never `None`.
- **`completion_status`**: `"success"`, `"max_iterations"`, or `"error"` (see matrix below).
- **`errors`**: on `"error"`, used to surface original exception(s) without losing cause (BR-004).

### Completion status / error matrix (FR-008)

| Status | Meaning | Applicable modes |
| --- | --- | --- |
| `success` | Primary phase (and reflection, if run) completed normally. | `minimal`, `react` |
| `max_iterations` | `max_react_iterations` exhausted before a terminal assistant message without further tool calls. | `react` only |
| `error` | Model/provider error (BR-004), tool failure (BR-001), unknown tool, or reflection-step failure (BR-006). | `minimal`, `react` |

## Tool contract

- Register tools as LangChain **`BaseTool`** instances or **plain callables**; callables are wrapped internally for LangGraph / `bind_tools`.
- Supply them in **`AgentConfig.tools`** or override with **`create_agent(..., tools=...)`** (the override replaces `config.tools` for validation and graph wiring).
- Tool **names** and **schemas** follow LangChain conventions (e.g. `@tool` decorator sets name and description; function parameters define the tool schema).
- In **`react`** mode, the graph executes tool calls the model requests until termination or cap; failures surface as **`completion_status="error"`** per BR-001.

### ReAct mode

When `agent_mode="react"`, `create_agent` builds a compiled graph with an **agent** node (model + `bind_tools`) and a **tools** node. The assembled prompt is merged into a `SystemMessage` at index 0 on every model call, same as minimal mode.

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

**Termination (`output.completion_status`)** in ReAct is summarized in the completion status table above.

### Reflection

When `reflection_instructions` is a non-`None` string (non-empty after strip — see factory validation), the compiled graph may run **one** extra model call after the primary phase **only** if `output.completion_status` is already **`"success"`** (**BR-006**). The reflection prompt is a `SystemMessage` with the instructions and a `HumanMessage` with the provisional primary assistant text; the Runnable’s final `output.text` is the reflection model’s reply, still with `completion_status="success"` if that call succeeds.

Reflection **does not** run when the primary phase ends with `"max_iterations"` (ReAct) or `"error"`. If the reflection call raises, the run finishes with `completion_status="error"`, `text=""`, and no silent fallback to the primary answer (**BR-006**).

## Concurrency (NFR-007)

The module **does not** guarantee that **concurrent** `.invoke` / `.ainvoke` (or overlapping batch entries) against the **same compiled Runnable instance** is safe across threads or async tasks. Callers **must** **serialize** invocations per Runnable instance or **use separate compiled graphs** for parallel work unless a future release documents stronger guarantees.

## Logging

Library loggers live under the `generic_agent` namespace (see `generic_agent.logging_config`). **BR-007**: at **INFO** and below, logs must not include full assembled prompts, raw tool arguments, or model response bodies—only safe metadata (counts, static labels) is appropriate. **DEBUG** messages that could relate to message bodies are guarded with `isEnabledFor(DEBUG)` and are documented as redacted; turn DEBUG on only in controlled environments.

## Benchmarks

Minimal-mode orchestration overhead (no network) is checked by `benchmarks/bench_minimal.py` against **NFR-003**; methodology and the declared CI runner class are described in `benchmarks/README.md`.

## Integration documentation checklist (FR-014 / VC-026)

For maintainers and consumers, published docs cover:

- [x] Factory parameters (all `AgentConfig` fields; `agent_mode` explicit / auto / `tools` pairing and merge order)
- [x] Message schema and `SystemMessage` at index 0 (FR-009)
- [x] Tool contract (registration, naming, schema, ReAct execution)
- [x] XML vs Markdown selection (`template_mode`)
- [x] Completion status / error matrix (`success` / `max_iterations` / `error`)
- [x] Opt-in real-LLM test instructions
- [x] LangSmith tracing: required vars, `.env` example, project auto-creation (FR-100, NFR-101)
- [x] Concurrency: serialize per-instance use or separate graphs (NFR-007)

Governance for breaking API changes: see **`CHANGELOG.md`** and **`CONTRIBUTING.md`**.
