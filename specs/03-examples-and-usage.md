# Specification: Examples, usage documentation, and runnable samples

| Field | Value |
|-------|-------|
| Version | 0.1 |
| Last Updated | 2026-05-10 |
| Status | Draft |

## Relationship to prior specs

This document **extends** [Specification: Generic ReAct Agent (LangGraph)](./01-generic-react-agent.md) and [Specification: Unified agent generation](./02-unify-agent-generation.md). Requirements **re-stated** from those specs cite their identifiers (for example **FR-009**, **FR-010**, **FR-011**, **FR-015**, **BR-006**). New requirements introduced here use the **2xx** range.

Re-stated identifiers used in this spec:

| Identifier | One-line summary |
|------------|-----------------|
| **FR-008** | Agent graph terminates with `completion_status` in the output state |
| **FR-009** | Input state carries a `messages` list; system prompt is merged at index 0 |
| **FR-010** | Optional `reflection_instructions` triggers a second LLM call to critique the primary answer |
| **FR-011** | `create_agent(config)` is the sole public factory that compiles and returns the agent Runnable |
| **FR-015** | `agent_mode` governs graph topology: `minimal` = no tools, `react` = tool-calling loop |
| **FR-103** | `agent_mode="auto"` resolves to `minimal` when effective tools is empty, `react` otherwise |
| **BR-006** | Reflection is an optional extra model call; it does not alter the primary answer |

## Purpose

Integrators need **copy-paste-ready patterns** and **offline-verifiable examples** for common agent shapes: single-shot summarization, multi-turn dialogue via an explicit message thread, and ReAct with datetime-aware tools plus optional quality gates. This specification defines **USAGE.md** content (three scenarios), a dedicated **`examples/`** package of runnable code, and **pytest** coverage that pins those patterns to the public factory (**FR-011** from spec-01, unified per spec-02) without requiring live LLM credentials by default.

## Scope

### In

- A root-level **`USAGE.md`** that explains three scenarios:
  1. Simple summarization agent (**minimal** / **auto** with empty effective tools, per **FR-015** / **FR-103**).
  2. Conversation agent with **short-term memory** implemented as **caller-maintained** `messages` threads (**FR-009**).
  3. **ReAct** agent with a **datetime** tool suggesting a meal by hour, plus **two** validation layers documented distinctly:
     - **Library reflection** (`reflection_instructions` non-`None`, **FR-010**, **BR-006**) as an optional LLM critique of the primary answer.
     - **Deterministic** “no milk” validation using Python’s **`inspect`** module over a structured recipe object exposed in example code (application-side check, not a graph built-in).
- An **`examples/`** directory containing:
  - Small modules (or scripts) implementing each scenario using **`create_agent`** per **FR-011**.
  - **`examples`-local tests** that run under default `pytest` (no `GENERIC_AGENT_REAL_LLM` gate).
- **`pyproject.toml`** **`testpaths`** updated so `pytest` collects **`examples`** tests alongside **`tests`**.

### Out

- A **built-in** conversation memory store, checkpointing, or summarization of history inside the library (callers own persistence and thread assembly; see **BR-201**).
- Guarantees that **LLM reflection** proves absence of allergens (**BR-202**); deterministic checks are illustrative only where specified.
- New agent modes, Runnable I/O changes, or vendor-specific SDK wiring beyond what parent specs already require.

## Actors

| Actor | Description | Permissions |
|-------|-------------|-------------|
| **Integrator** | Reads USAGE.md and copies examples | Runs examples and tests locally |
| **Module maintainer** | Keeps examples aligned with factory API | Updates USAGE.md when public contracts change |
| **CI** | Runs pytest | Executes `examples` tests in default suite |

## Functional requirements

**FR-201 (Must)** — USAGE scenarios  
**Given** the repository root **`USAGE.md`**, **when** a reader follows it end-to-end for each of the three scenarios in Purpose, **then** each scenario states which **`AgentConfig.agent_mode`** applies (**minimal**, **react**, or **auto** per **FR-103**), references **`create_agent`** (**FR-011**), and describes input as a state dict with **`messages`** per **FR-009**.

**FR-202 (Must)** — Summarization example  
**Given** the summarization scenario, **when** the integrator runs the corresponding example API (function or `if __name__ == "__main__"` entry), **then** the compiled Runnable uses **no tools** and completes with **`completion_status == "success"`** for stubbed successful model responses in tests (**FR-008** success path).

**FR-203 (Must)** — Conversation memory pattern  
**Given** the conversation scenario documentation, **when** the integrator applies it, **then** short-term memory is represented only by **appending** prior **`HumanMessage`** / **`AIMessage`** turns to **`messages`** before each **`invoke`**, with **no** library-managed buffer (**BR-201**).

**FR-204 (Must)** — Meal + datetime tool example  
**Given** the meal scenario, **when** the integrator inspects the example module, **then** it registers at least one **`langchain_core`** **`@tool`** (or equivalent **`BaseTool`**) that returns **hour-of-day** (or equivalent local time metadata) from **`datetime`**, and **`create_agent`** is called with **non-empty** tools so **`agent_mode`** resolves to **react** under **auto** or is explicitly **react** (**FR-015**, **FR-103**).

**FR-205 (Should)** — Reflection vs inspect distinction  
**Given** USAGE.md section for the meal scenario, **when** the reader compares “reflection” mentions, **then** the doc separates **LLM reflection** (**reflection_instructions**, **FR-010**) from **Python `inspect`-based** validation of structured recipe data (**BR-203**).

**FR-206 (Must)** — Examples folder tests  
**Given** the **`examples`** test module(s), **when** **`uv run pytest`** runs from the repository root with default settings, **then** tests for FR-202–FR-204 pass using **stub** chat models (no network), following **Given / When / Then / Clean** structure (Given: preconditions and fixtures; When: the single action under test; Then: assertions on output; Clean: mock/patch teardown via `pytest` fixtures or `with` blocks).

## Business rules

**BR-201** — **Short-term memory** in examples means **caller-held** message lists only; the library does not persist threads. **Rationale**: aligns with **FR-009** input contract without expanding scope to storage. **Exceptions**: none.

**BR-202** — **LLM reflection** output is **not** a certification of dietary safety. **Rationale**: reflection is an extra model call (**BR-006**); correctness for allergens requires domain validation outside the model. **Exceptions**: none.

**BR-203** — The **`inspect`** validation in the meal example operates on **Python objects** supplied by example code (for example a **`Recipe`** dataclass instance), not on arbitrary markdown. **Rationale**: keeps verification deterministic in tests. **Exceptions**: none.

## Non-functional requirements

**NFR-201 (Must)** — Example test runtime  
**Given** default pytest on CI-sized hardware, **when** only **`tests`** and **`examples`** unit tests run (no real LLM), **then** the **`examples`** test suite completes in **≤ 5 seconds** total wall time (all example tests combined, excluding collection overhead).

**NFR-202 (Must)** — No secrets in examples  
**Given** example modules and tests, **when** a maintainer greps for **`OPENAI_API_KEY`**, **`ANTHROPIC_API_KEY`**, or literal bearer tokens, **then** there are **no** matches in **`examples/`** (real keys remain opt-in under **`tests/integration_real`** only).

## Data & interfaces

- **`USAGE.md`**: Markdown; links to files under **`examples/`**.
- **Example modules**: Python 3.10+, import **`generic_agent.config.AgentConfig`**, **`generic_agent.factory.create_agent`**, **`langchain_core.messages`**, tools via **`langchain_core.tools.tool`**. Requires **`langchain_core >= 0.3`**.
- **`Recipe` dataclass**: used in the meal example and its tests. Minimum definition:

  ```python
  from dataclasses import dataclass

  @dataclass
  class Recipe:
      name: str
      ingredients: list[str]   # each element is a lowercase ingredient token
  ```

  Additional fields are permitted but ignored by the milk-check helper. `ingredients` is **required** and must be a `list[str]`.

- **Recipe inspect helper**: function documented in USAGE.md that accepts a **`Recipe`** instance and returns **`bool`** (`True` = no forbidden ingredients). It is implemented using **`inspect.getmembers`** to retrieve field values (rather than direct attribute access) to illustrate Python's `inspect` API as an educational pattern per **FR-205** / **BR-203**. Implementations may additionally call **`dataclasses.is_dataclass`** as a guard before iterating members.

## Verification criteria

**VC-201: USAGE lists three scenarios**  
**Scenario**: Documentation completeness.  
**Input/State**: `USAGE.md` at repository root.  
**Expected Result**: File contains three clearly labeled sections matching Purpose (summarization; conversation memory; meal + datetime + reflection/inspect).  
**Failure mode covered**: Missing scenario or merged headings that omit one pattern.

**VC-202: Summarization stub invocation**  
**Scenario**: Minimal/auto empty-tools summarization.  
**Input/State**: Example summarization builder + stub model returning fixed **`AIMessage`**.  
**Expected Result**: **`invoke`** returns **`output.completion_status == "success"`** and non-empty **`output.text`** when stub supplies text.  
**Failure mode covered**: Wrong mode/tools pairing (**FR-015**).

**VC-203: Conversation memory thread growth**  
**Scenario**: Second turn sees prior turn in **`messages`**.  
**Input/State**: Stub records **`messages`** passed to **`invoke`** on second call.  
**Expected Result**: Second **`invoke`** **`messages`** include prior **`HumanMessage`** and **`AIMessage`** content in order after system merge at index 0 (**FR-009**).  
**Failure mode covered**: Dropping history between turns.

**VC-204: Meal tool invoked**  
**Scenario**: ReAct loop reaches tool node.  
**Input/State**: Stub model forces one tool call then terminal assistant message; datetime tool fixture returns **hour = 12** (noon) regardless of wall-clock time.  
**Expected Result**: Tool ran at least once; final **`completion_status == "success"`**.  
**Failure mode covered**: Graph never executes tools.

**VC-205: Inspect milk check**  
**Scenario**: Deterministic ingredient gate.  
**Input/State**: **`Recipe`** instances with ingredient lists with and without milk synonyms.  
**Expected Result**: Helper returns **`True`** only when no forbidden substring matches **documented** milk keyword list used in tests.  
**Failure mode covered**: False negative on obvious `"milk"` token.

**VC-206: pytest collects examples**  
**Scenario**: Default test discovery.  
**Input/State**: **`pyproject.toml`** **`testpaths`** includes **`examples`**.  
**Expected Result**: `uv run pytest --collect-only -q` lists tests under **`examples/`**.  
**Failure mode covered**: Examples skipped by CI.

**VC-207: USAGE separates LLM reflection from inspect validation**  
**Scenario**: Documentation distinction (FR-205).  
**Input/State**: `USAGE.md` at repository root.  
**Expected Result**: The meal scenario section contains two clearly labeled sub-sections (or labeled paragraphs) — one for **LLM reflection** (referencing `reflection_instructions`) and one for **Python `inspect` validation** (referencing the `Recipe` helper) — that appear as distinct blocks, not merged into a single paragraph.  
**Failure mode covered**: A reader conflates LLM reflection with deterministic ingredient checking.

**VC-208: Example test suite completes within time budget**  
**Scenario**: NFR-201 runtime cap.  
**Input/State**: `uv run pytest examples/ --tb=no -q` on CI-sized hardware (single core, no network).  
**Expected Result**: Total wall time reported by pytest is **≤ 5 seconds**.  
**Failure mode covered**: Example tests accidentally performing I/O or sleeping.

**VC-209: No API keys in examples directory**  
**Scenario**: NFR-202 secret hygiene.  
**Input/State**: `grep -r "OPENAI_API_KEY\|ANTHROPIC_API_KEY" examples/` run from repository root.  
**Expected Result**: Command exits with **no matches** (non-zero exit code from grep, or empty output).  
**Failure mode covered**: Hardcoded credentials committed to the examples package.

**VC-210: Summarization example handles stub model error**  
**Scenario**: Failure path for the summarization agent.  
**Input/State**: Stub chat model configured to raise `Exception("model error")` on invocation.  
**Expected Result**: `invoke` either propagates the exception (let it surface to the caller) or returns a state with `completion_status != "success"` — the test asserts whichever contract the library documents; the agent does **not** silently return a success status.  
**Failure mode covered**: Error swallowed and falsely reported as success.

## Open Questions

None.

## Assumptions

- **A-201**: Integrators already inject a real chat model at runtime; examples may use stubs in tests only.
- **A-202**: “Milk ingredients” in deterministic checks uses an explicit, documented keyword list in example code (not exhaustive for all languages or synonyms).
