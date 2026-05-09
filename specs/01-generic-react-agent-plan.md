# Implementation Plan: Generic ReAct Agent (LangGraph)

**Spec**: [`specs/01-generic-react-agent.md`](./01-generic-react-agent.md) (v0.6)

This plan builds a Python package (`generic_agent`) that exposes a LangGraph-based factory returning a compiled Runnable graph. The graph supports minimal single-call, ReAct tool-loop, and optional reflection modes; prompts are assembled from named logical parts using caller-selectable XML or Markdown serialization; the chat model and tools are fully caller-supplied. Eight self-contained iterations deliver a green, testable increment at every stage.

---

## Iteration 1: Project Scaffold

**Goal**: Establish the package layout, dependency metadata, pytest infrastructure, and CI matrix so every subsequent iteration starts from a clean, reproducible baseline.

**Scope**:
- `pyproject.toml` declaring package `generic_agent`, Python `>=3.10`, and dependency floors `langgraph >= 0.2`, `langchain-core >= 0.3` (NFR-001, NFR-006)
- `uv.lock` (or `poetry.lock`) checked into VCS (NFR-002)
- Package skeleton: `src/generic_agent/__init__.py` (empty public surface for now)
- `pytest` configuration with a custom marker `real_llm` (opt-in, not collected by default) plus `conftest.py` that skips `real_llm` tests when a sentinel env var (e.g. `GENERIC_AGENT_REAL_LLM`) is absent (NFR-004)
- GitHub Actions (or equivalent) CI workflow running offline tests on Python 3.10, 3.11, and 3.12 (NFR-001)
- `CHANGELOG.md` stub with semver policy statement referencing NFR-005

**Out of scope**:
- Any agent or prompt logic
- Real-LLM credentials or integration tests
- Documentation beyond inline README stub

**Success criteria**:
- VC-014: `uv run pytest` (no extra flags) completes with zero tests collected from `real_llm` marker and zero failures
- VC-018: CI matrix runs and passes on Python 3.10, 3.11, and 3.12 (lint + offline suite)
- VC-019: `uv sync --frozen` (or equivalent) resolves cleanly; `pyproject.toml` dependency section contains `langgraph >= 0.2` and `langchain-core >= 0.3`
- VC-021: `CHANGELOG.md` states that breaking changes to factory signatures or Runnable I/O require a major semver bump

**Documentation updates**:
- `README.md`: project title, one-paragraph purpose, "how to install" and "how to run tests" sections (stub — complete content deferred to Iteration 8)
- `CHANGELOG.md`: semver policy statement

**Commit message** (draft):
`chore: scaffold package, CI matrix, pytest marker infrastructure`

---

## Iteration 2: Prompt Assembly

**Goal**: Implement the prompt builder — XML and Markdown serialization of named prompt sections — with full validation and unit tests, so every later iteration can rely on a correct, tested assembly layer.

**Scope**:
- `src/generic_agent/prompt.py`:
  - `PromptConfig` dataclass (or Pydantic model) holding all prompt fields: `role_persona` (required), `context_background`, `instructions_task`, `rules_constraints`, `output_format`, `examples` (all `str | None`), `template_mode: Literal["xml", "markdown"]`
  - Validation at construction: `role_persona` empty or whitespace-only → `ValueError` naming the field (FR-002)
  - `assemble(config: PromptConfig) -> str` function:
    - XML mode: emits only present sections using canonical element names `<role>`, `<context>`, `<instructions>`, `<rules>`, `<output_format>`, `<examples>` in that deterministic order; absent sections omitted entirely (BR-002)
    - Markdown mode: emits only present sections as `## Role`, `## Context`, `## Instructions`, `## Rules`, `## Output Format`, `## Examples` with a blank line between sections; absent sections omitted (BR-002)
- `tests/unit/test_prompt.py` covering VC-001, VC-002, VC-003, VC-010, VC-011 (partial: role validation only here; reflection validation in Iteration 3)

**Out of scope**:
- Factory, graph, or model integration
- `reflection_instructions` field (lives on `AgentConfig`, not `PromptConfig`)
- "preserve labels" mode (post-MVP per BR-002)

**Success criteria**:
- VC-001: `pytest tests/unit/test_prompt.py::test_role_required` — `ValueError` raised when `role_persona` is whitespace-only; error message references `role_persona`
- VC-002: `pytest tests/unit/test_prompt.py::test_xml_all_sections` — parsed XML (via `xml.etree.ElementTree`) contains exactly the six canonical elements in order `role → context → instructions → rules → output_format → examples`; no absent-section placeholders
- VC-003: `pytest tests/unit/test_prompt.py::test_markdown_role_and_instructions` — output contains `## Role` and `## Instructions`; absent sections (`## Context`, `## Rules`, `## Output Format`, `## Examples`) do not appear
- VC-010: `pytest tests/unit/test_prompt.py::test_mode_parity` — same `instructions_task` content appears in both XML and Markdown outputs when provided
- `uv run pytest tests/unit/` — all pass, no network

**Documentation updates**:
- Docstrings on `PromptConfig` and `assemble()` describing field semantics, section order, and both template modes
- `README.md`: add "Prompt configuration" subsection listing all fields and the XML/Markdown heading map

**Commit message** (draft):
`feat: prompt assembly — XML and Markdown serialization with section validation`

---

## Iteration 3: Factory, AgentConfig, and Minimal Mode

**Goal**: Implement the public factory, full configuration validation, and the minimal-mode graph (single LLM call with SystemMessage channel), delivering a working, invocable Runnable for the simplest use case.

**Scope**:
- `src/generic_agent/config.py`:
  - `AgentConfig` dataclass/Pydantic model with all fields from spec Data & Interfaces: `agent_mode`, `tools`, `max_react_iterations`, `reflection_instructions`, plus all `PromptConfig` fields (or embeds `PromptConfig`)
  - Validation (all raise `ValueError` with the offending field named):
    - `role_persona` empty (FR-002) — delegates to `PromptConfig`
    - `agent_mode == "react"` and `tools` empty (FR-015 / VC-023)
    - `agent_mode == "minimal"` and `tools` non-empty (FR-015 / VC-027)
    - `agent_mode == "react"` and `max_react_iterations` not in `[1, 500]` (FR-018 / VC-029)
    - `agent_mode == "minimal"` and `max_react_iterations` is an explicit non-`None` value (FR-018 / VC-030)
    - `reflection_instructions` is non-`None` but strips to empty (BR-005 / VC-011)
- `src/generic_agent/output.py`:
  - `AgentOutput` dataclass with fields `text: str` and `completion_status: Literal["success", "max_iterations", "error"]` (FR-008 vocabulary)
- `src/generic_agent/graphs/minimal.py`:
  - `build_minimal_graph(config: AgentConfig, model) -> Runnable`
  - Single LangGraph node: prepend assembled `SystemMessage` at position 0 of input thread (replaces any existing `SystemMessage` at position 0); call injected model; return `AgentOutput` with `completion_status="success"` on normal return, `"error"` on exception (BR-004: original exception chained)
  - `text` field is `""` (not `None`) when model returns empty content (FR-017)
- `src/generic_agent/factory.py`:
  - `create_agent(config: AgentConfig, model, tools=None) -> Runnable` — validates config, dispatches to `build_minimal_graph` when `agent_mode == "minimal"` (ReAct dispatched in Iteration 4)
- `tests/unit/test_factory_validation.py` — all validation VCs
- `tests/unit/test_minimal_graph.py` — stub model tests for message channel, output shape, error propagation

**Out of scope**:
- ReAct graph (Iteration 4)
- Reflection (Iteration 5)
- Real-LLM tests (Iteration 7)

**Success criteria**:
- VC-001: factory raises `ValueError` for whitespace-only `role_persona`
- VC-008: `create_agent(config, stub_model)` returns an object with `.invoke` and `.ainvoke` methods
- VC-011: factory raises `ValueError` for `reflection_instructions=" "` (whitespace-only non-`None`)
- VC-016: `test_minimal_graph.py::test_system_message_channel` — stub model spy receives `[SystemMessage, *user_turns]`; no `role_persona` text in any `HumanMessage`
- VC-017: `test_minimal_graph.py::test_empty_graph_shape` — compiling same config + same stub model twice yields identical node/edge sets (via `graph.get_graph()`)
- VC-023: `ValueError` for `agent_mode="react"` + empty tools
- VC-024: stub model accepts call with no `HumanMessage` turns; output has `completion_status="success"`
- VC-027: `ValueError` for `agent_mode="minimal"` + non-empty tools
- VC-028: stub returning empty string → `output.text == ""` and `output.completion_status == "success"`
- VC-029: `ValueError` for `max_react_iterations=0`, `-1`, `501` with `agent_mode="react"`
- VC-030: `ValueError` for `max_react_iterations=50` with `agent_mode="minimal"`
- `uv run pytest tests/unit/` — all pass, no network

**Documentation updates**:
- Docstrings on `AgentConfig`, `AgentOutput`, `create_agent()` covering all parameters, validation rules, and the `SystemMessage` channel contract
- `README.md`: "Factory parameters" section listing `agent_mode`, `tools` pairing rules, `max_react_iterations` bounds, `reflection_instructions` semantics

**Commit message** (draft):
`feat: factory, AgentConfig validation, minimal-mode graph with SystemMessage channel`

---

## Iteration 4: ReAct Mode

**Goal**: Implement the tool-loop graph, termination conditions, and completion status for ReAct mode, producing a fully testable multi-step agent with offline stub tests.

**Scope**:
- `src/generic_agent/graphs/react.py`:
  - `build_react_graph(config: AgentConfig, model, tools) -> Runnable`
  - LangGraph tool node wired to LangChain tool-binding conventions; loop continues while model emits tool calls
  - Termination: model returns terminal assistant message → `completion_status="success"`; `max_react_iterations` reached → `completion_status="max_iterations"`; model/tool exception → `completion_status="error"` (BR-001, BR-004)
  - `text` is `""` not `None` on empty model output (FR-017)
  - Provider credentials must not appear in graph logic (FR-007)
- `create_agent` factory dispatches to `build_react_graph` when `agent_mode == "react"`
- `tests/unit/test_react_graph.py`:
  - Stub model that always requests tools (forces `max_iterations` cutoff at low cap)
  - Stub model with one tool call then terminal message (normal completion)
  - Stub tool that raises an exception (BR-001 surface)
  - Step-count spy wrapper satisfying VC-015 observability strategy

**Out of scope**:
- Reflection (Iteration 5)
- Real-LLM tests (Iteration 7)

**Success criteria**:
- VC-006: `test_react_graph.py::test_max_iterations_cutoff` — `output.completion_status == "max_iterations"` when stub model always requests tools and cap is set to 1; no reflection runs even when `reflection_instructions` is non-`None`
- VC-013: `test_react_graph.py::test_tool_exception` — tool raising `RuntimeError` → `output.completion_status == "error"`; graph does not loop indefinitely
- VC-015: `test_react_graph.py::test_step_counts` — spy wrapper confirms 1 model delegation for 0-tool-call run, 2 for 1-tool-call run (primary + one tool-call turn)
- VC-017: `test_react_graph.py::test_graph_shape_determinism` — compiling same react config twice yields identical `get_graph()` node/edge structure
- VC-009: `test_react_graph.py::test_multi_instance_independence` — two graphs with separate spy models show no crossed invocation counts
- `uv run pytest tests/unit/` — all pass, no network

**Documentation updates**:
- Docstrings on `build_react_graph()` describing termination conditions, tool contract, and `max_react_iterations` behavior
- `README.md`: "ReAct mode" subsection with tool registration example and termination status table

**Commit message** (draft):
`feat: ReAct tool-loop graph with max_iterations cutoff and tool failure handling`

---

## Iteration 5: Reflection

**Goal**: Add the optional reflection step (a second LLM call conditional on primary `"success"`) and all associated guard logic, making FR-010 and BR-006 fully exercisable offline.

**Scope**:
- `src/generic_agent/graphs/reflection.py`:
  - `maybe_add_reflection(graph_builder, config: AgentConfig, model)` — conditional node added to both minimal and react graph builders when `reflection_instructions` is a valid non-`None` string
  - Runs **only** when `completion_status == "success"` after primary phase (BR-006); skips on `"max_iterations"` or `"error"`
  - Reflection LLM call receives provisional assistant message plus `reflection_instructions` assembled into a prompt; final `text` is the reflection output; `completion_status` remains `"success"` on normal return
  - Error during reflection LLM call → `completion_status = "error"`, original exception chained (BR-006 / BR-004); no silent fallback to primary output
- `build_minimal_graph` and `build_react_graph` updated to call `maybe_add_reflection`
- `tests/unit/test_reflection.py`:
  - Reflection runs on `"success"` — spy confirms two model delegations for minimal + reflection
  - Reflection skipped on `"max_iterations"` — spy confirms no extra delegation
  - Reflection skipped on `"error"` — spy confirms no extra delegation
  - Reflection LLM call itself raises → `completion_status == "error"`, no fallback

**Out of scope**:
- Real-LLM reflection scenario (Iteration 7)

**Success criteria**:
- VC-007 (offline portion): `test_reflection.py::test_reflection_runs_on_success` — spy counts 2 delegations; `test_reflection.py::test_reflection_skipped_on_max_iterations` — spy counts same as non-reflection run; `test_reflection.py::test_reflection_skipped_on_error` — same
- VC-011: still passing (factory rejects whitespace `reflection_instructions`) — `uv run pytest tests/unit/test_factory_validation.py`
- VC-015: spy-wrapper delegation counts correct across all four cases (minimal, react, reflection-on, reflection-off)
- `uv run pytest tests/unit/` — all pass, no network

**Documentation updates**:
- Docstring on `maybe_add_reflection()` documenting BR-006 guard conditions and error propagation behavior
- `README.md`: "Reflection" subsection describing `reflection_instructions` semantics, when reflection runs/skips, and the error-during-reflection behavior

**Commit message** (draft):
`feat: optional reflection step with BR-006 guards and error propagation`

---

## Iteration 6: Error Handling, Logging Hygiene, and Benchmarks

**Goal**: Harden error propagation through the graph boundary, enforce logging hygiene at INFO and below, handle the empty-output edge case explicitly in tests, and deliver a passing NFR-003 benchmark on the declared CI runner class.

**Scope**:
- `src/generic_agent/logging_config.py` (or inline in graph modules):
  - Module-level logger using stdlib `logging`; INFO and below must not emit assembled prompt text, tool arguments, or model responses (BR-007)
  - Debug-level calls, if any, wrapped behind `if logger.isEnabledFor(logging.DEBUG)` guards with documented redaction policy
- `tests/unit/test_error_propagation.py`:
  - Stub model raises `ConnectionError` → `AgentOutput.completion_status == "error"`; exception cause preserved via `__cause__` or `.errors` observable (VC-012 / BR-004)
- `tests/unit/test_logging.py`:
  - Caplog fixture at INFO level; happy-path minimal invocation produces no log records containing assembled prompt substring (VC-022 / BR-007)
- `tests/unit/test_edge_cases.py`:
  - Stub model returning `None` text and stub returning `""` text; both → `output.text == ""` and `output.completion_status == "success"` (VC-028 / FR-017)
- `benchmarks/bench_minimal.py`:
  - `pytest-benchmark` (or stdlib `timeit`) script comparing minimal Runnable vs bare stub invocation; declares CI runner class in a `benchmarks/README.md`; asserts median overhead ≤ 50 ms (NFR-003 / VC-020)
  - CI workflow step runs benchmark on declared runner class; skip condition documented in workflow YAML comment when runner class differs

**Out of scope**:
- Real-LLM tests

**Success criteria**:
- VC-012: `pytest tests/unit/test_error_propagation.py` — `ConnectionError` cause preserved across graph boundary
- VC-022: `pytest tests/unit/test_logging.py` — no assembled prompt text in INFO-level caplog output during a happy-path run
- VC-028: `pytest tests/unit/test_edge_cases.py` — both None and `""` model outputs produce `output.text == ""` and `completion_status == "success"`
- VC-020: `python benchmarks/bench_minimal.py` on declared CI runner → printed/asserted median overhead ≤ 50 ms; `benchmarks/README.md` names the machine class
- `uv run pytest tests/unit/` — all pass, no network

**Documentation updates**:
- `benchmarks/README.md`: declared CI runner class, benchmark methodology, skip conditions
- `README.md`: "Logging" subsection documenting BR-007 contract and opt-in debug behavior

**Commit message** (draft):
`feat: error propagation, logging hygiene, empty-output handling, NFR-003 benchmark`

---

## Iteration 7: Real-LLM Integration Tests

**Goal**: Deliver the three real-LLM functional scenarios required by FR-013, gated behind the `real_llm` pytest marker and an environment variable, using provider-agnostic assertions.

**Scope**:
- `tests/integration_real/conftest.py`:
  - Skips entire directory unless `GENERIC_AGENT_REAL_LLM=1` env var is set and a model name env var (e.g. `GENERIC_AGENT_MODEL`) is present; prints a clear skip message otherwise (NFR-004)
  - Constructs the injected chat model from env vars (provider-agnostic: any LangChain-compatible `BaseChatModel`; Anthropic or OpenAI chosen by env var)
- `tests/integration_real/test_scenario_minimal.py` (VC-004):
  - Builds `agent_mode="minimal"` Runnable; invokes with a simple factual prompt
  - Asserts: `output.text` is non-empty string; `output.completion_status == "success"`; spy wrapper delegation count == 1 (no reflection)
- `tests/integration_real/test_scenario_react.py` (VC-005):
  - Defines a side-effecting `get_current_time` tool that records calls and returns a fixed sentinel string
  - Builds `agent_mode="react"` Runnable; prompt requires the model to call the tool to answer
  - Asserts: tool called ≥ 1 time (side-effect counter); `output.text` contains sentinel; `output.completion_status == "success"`
- `tests/integration_real/test_scenario_reflection.py` (VC-007):
  - Runs same prompt twice: once with `reflection_instructions=None`, once with a non-empty string
  - Spy wrapper asserts delegation count == 1 for no-reflection run, == 2 for reflection run
  - Qualitative assertion: reflection output is non-empty and differs from primary (or is at least a string)

> **Ambiguity flag**: The spec (Open Question 2) does not specify which provider to use as the canonical CI integration target. This iteration parameterises by env vars (`GENERIC_AGENT_MODEL`, `GENERIC_AGENT_PROVIDER`, plus each provider’s native API key env var, e.g. `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`) so any conforming provider works. The CI integration workflow (secrets, spend guards) must be configured separately by the maintainer before this suite runs in automated CI.

**Out of scope**:
- Hardcoded provider SDK imports in graph core (injected at test time only)
- Cost-cap or rate-limit logic (out of spec scope)

**Success criteria**:
- VC-014: `uv run pytest` (no flags) still completes offline with zero integration tests collected
- VC-004: `GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_minimal.py` — passes; delegation count == 1
- VC-005: `GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_react.py` — tool side-effect counter ≥ 1; output contains sentinel string; `completion_status == "success"`
- VC-007: `GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_reflection.py` — delegation counts 1 vs 2; reflection output non-empty
- FR-013 satisfied: three distinct scenarios exercise real model with provider-agnostic assertions

**Documentation updates**:
- `README.md`: "Running real-LLM tests" section listing required env vars, provider setup instructions, spend-guard advice, and the `GENERIC_AGENT_REAL_LLM=1` invocation pattern
- `tests/integration_real/README.md`: test prerequisites and how to add new providers

**Commit message** (draft):
`test: real-LLM integration suite — minimal, ReAct, and reflection scenarios`

---

## Iteration 8: Documentation and Compliance

**Goal**: Complete all user-facing documentation, publish the concurrency contract, and satisfy every remaining VC that is documentation-only, leaving the project ready for a 1.0.0 release tag.

**Scope**:
- `README.md` full pass — ensure all required sections from FR-014 / VC-026 are present and accurate:
  - Factory parameters (all `AgentConfig` fields, `agent_mode`/`tools` pairing rules)
  - Message schema and `SystemMessage` channel contract (FR-009)
  - Tool contract (how tools are registered, naming, schema)
  - XML vs Markdown section selection
  - Completion status / error matrix (`"success"` / `"max_iterations"` / `"error"`)
  - Real-LLM test instructions (from Iteration 7)
  - **NFR-007 concurrency note** (same-instance concurrent invocations not guaranteed safe; callers must serialize or use separate graphs)
- `CHANGELOG.md` final entry for 1.0.0 with migration note template
- `docs/` (optional, project choice): `mkdocs.yml` or Sphinx stub that builds cleanly via `mkdocs build` / `sphinx-build` for VC-026 CI check
- CI workflow: add a docs-build step that runs the doc builder and fails on errors (VC-026)
- Inline docstring audit: ensure `create_agent`, `AgentConfig`, `AgentOutput`, and `PromptConfig` all match published API docs

**Out of scope**:
- Actual hosting of docs (post-MVP)

**Success criteria**:
- VC-025: `README.md` contains the NFR-007 concurrency warning verbatim or equivalently — grep check: `grep -i "serialize\|concurrent" README.md` returns a match
- VC-026: docs build (`mkdocs build` or `sphinx-build`) completes without errors; README contains sections for all items in FR-014 checklist (factory params, message schema, tool contract, XML/Markdown, status/error matrix, real-LLM instructions, concurrency note)
- VC-021: `CHANGELOG.md` documents major-semver policy; maintainer PR template or CONTRIBUTING note references it
- `uv run pytest tests/unit/` — all pass, no network (regression check)
- `uv run pytest` — offline suite still green, real-LLM suite still skipped without env var

**Documentation updates**:
- This iteration _is_ the documentation update; all subsections enumerated in Scope above

**Commit message** (draft):
`docs: complete README, concurrency contract, compliance checklist, docs-build CI step`

---

## Final Verification

Cross-check every requirement from the spec against its VC(s), the iteration that delivers it, and how to verify:

| Requirement | VC(s) | Iteration(s) | Verification |
|-------------|-------|--------------|--------------|
| FR-001 | VC-002, VC-003, VC-010 | 2 | `pytest tests/unit/test_prompt.py` |
| FR-002 | VC-001 | 2, 3 | `pytest tests/unit/test_prompt.py::test_role_required` |
| FR-003 | VC-002, VC-003, VC-010 | 2 | XML parse + Markdown heading check |
| FR-004 | VC-002, VC-003 (indirect) | 2 | Section order in XML parse output |
| FR-005 | VC-004, VC-015 | 3, 7 | Spy wrapper counts + real-LLM run |
| FR-006 | VC-004, VC-015 | 3, 7 | Delegation count == 1 for minimal |
| FR-007 | VC-005, VC-006, VC-015 | 4, 7 | Tool side-effect + max_iterations cutoff |
| FR-008 | VC-004, VC-005, VC-006 | 3, 4, 5 | `completion_status` values in output |
| FR-009 | VC-016 | 3 | Spy confirms `[SystemMessage, ...]` input to model |
| FR-010 | VC-007, VC-015 | 5, 7 | Delegation count 1 vs 2; real-LLM reflection run |
| FR-011 | VC-008 | 3 | `hasattr(runnable, "invoke")` + `ainvoke` |
| FR-012 | VC-009 | 4 | Two independent graph instances, no crossed state |
| FR-013 | VC-004, VC-005, VC-007 | 7 | `GENERIC_AGENT_REAL_LLM=1 pytest tests/integration_real/` |
| FR-014 | VC-026 | 8 | Docs-build CI step passes; README section checklist |
| FR-015 | VC-023, VC-027 | 3 | `pytest tests/unit/test_factory_validation.py` |
| FR-016 | VC-024 | 3 | Stub model accepts no `HumanMessage`; no fabricated user text |
| FR-017 | VC-028 | 3, 6 | `output.text == ""` and `completion_status == "success"` for empty model response |
| FR-018 | VC-029, VC-030 | 3 | `ValueError` for `max_react_iterations` out of bounds or minimal-mode mismatch |
| BR-001 | VC-005, VC-013 | 4 | Tool exception → `completion_status == "error"`, no infinite loop |
| BR-002 | VC-002, VC-003 | 2 | Absent sections absent in both XML and Markdown output |
| BR-003 | VC-017 | 3, 4 | `get_graph()` node/edge parity on double compile |
| BR-004 | VC-012 | 6 | `ConnectionError.__cause__` preserved across graph boundary |
| BR-005 | VC-011 | 3 | `ValueError` for whitespace-only `reflection_instructions` |
| BR-006 | VC-006, VC-007 | 5 | Reflection skip on `"max_iterations"` and `"error"`; reflection error propagates |
| BR-007 | VC-022 | 6 | caplog at INFO shows no assembled prompt text |
| NFR-001 | VC-018 | 1 | CI matrix passes on Python 3.10, 3.11, 3.12 |
| NFR-002 | VC-019 | 1 | `uv sync --frozen` clean install |
| NFR-003 | VC-020 | 6 | Benchmark ≤ 50 ms median on declared CI runner |
| NFR-004 | VC-014 | 1, 7 | `pytest` (no flags) completes offline |
| NFR-005 | VC-021 | 1, 8 | `CHANGELOG.md` major-semver policy present |
| NFR-006 | VC-019 | 1 | `pyproject.toml` floor strings `langgraph >= 0.2`, `langchain-core >= 0.3` |
| NFR-007 | VC-025 | 8 | `README.md` concurrency warning present |

**Final acceptance test** — run in order on a clean clone:

```bash
# 1. Reproducible install
uv sync --frozen

# 2. Full offline suite (all iterations)
uv run pytest tests/unit/ -v

# 3. Docs build
mkdocs build --strict   # or: sphinx-build -b html docs/ _build/

# 4. Benchmark (on declared CI runner class)
python benchmarks/bench_minimal.py

# 5. Real-LLM suite (requires credentials)
GENERIC_AGENT_REAL_LLM=1 \
GENERIC_AGENT_PROVIDER=anthropic \
GENERIC_AGENT_MODEL=claude-3-5-haiku-20241022 \
ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
  uv run pytest tests/integration_real/ -v
```

All five commands must exit 0. Steps 1–4 must pass in CI without any secrets. Step 5 is opt-in and requires externally provisioned credentials.
