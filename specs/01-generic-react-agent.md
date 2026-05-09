# Specification: Generic ReAct Agent (LangGraph)

| Field | Value |
|-------|-------|
| Version | 0.6 |
| Last Updated | 2026-05-08 |
| Status | Draft |

## Purpose

Multiple services need a shared, vendor-neutral way to run LLM-driven agents that can scale from a minimal “single LLM call” workflow to a full ReAct loop with optional tool use and optional reflection, while keeping prompts consistent and composable. This specification defines a Python module that exposes a factory returning a LangGraph **Runnable** so callers can embed the same agent patterns across services without duplicating graph logic or tightly coupling to a single LLM provider. **LangGraph** is chosen so one compiled graph exposes a standard `.invoke` / `.ainvoke` contract and integrates with LangChain message types callers already use with pluggable chat models—avoiding bespoke orchestration per service while keeping provider-specific SDKs outside the core graph (**FR-005**).

## Scope

### In

- A Python package/module that builds LangGraph graphs for:
  - **Minimal mode**: one LLM invocation with a structured prompt (no tools, no reflection).
  - **ReAct mode**: iterative reasoning and action with injectable tools (stop conditions defined in requirements).
  - **Reflection mode (optional)**: an additional reflective step driven only when **`reflection_instructions` is supplied** (`None` means reflection **off**; see Data & Interfaces for empty-string semantics).
- Prompt assembly from named parts: **role/persona** (required); **context/background**, **instructions/task**, **rules/constraints**, **output format**, and **examples** (each optional when not required below).
- Pluggable LLM backends (multiple vendors) supplied by the caller as a dependency, not chosen inside the module by hard-coded vendor logic.
- Prompt serialization to support **either** XML-tagged sections **or** Markdown sectioned structure (caller-selectable), without changing the semantic parts list.
- A single public factory (or small, documented factory set) whose return type is a LangGraph **Runnable** suitable for `.invoke` / `.ainvoke` / batching as supported by that Runnable.
- Automated tests including **functional examples that exercise real LLM APIs** (not merely mocks), with documented prerequisites (credentials, optional skips).

### Out

- Hosting, HTTP APIs, queues, persistence, or UI for agents.
- Built-in implementations for every LLM vendor in existence; only **pluggability** and **conformance tests for a defined minimum vendor surface** are in scope (see Open Questions).
- Automatic tool discovery from codebases or OpenAPI introspection.
- Guarantees about token limits, cost caps, or rate limiting (callers remain responsible unless stated as future work).
- Non-LangGraph execution paths (e.g. raw SDK-only agents) unless explicitly needed as adapters behind the injected dependency.

## Actors

| Actor | Description | Permissions |
|-------|-------------|-------------|
| **Service developer** | Integrates the module into a microservice or job | Supplies LLM dependency, prompt parts, optional tools list, configuration; invokes the returned Runnable |
| **Module maintainer** | Owns releases and compatibility | Defines public API, LangGraph versioning policy, test matrix |
| **CI / tester** | Runs automated tests | May run real-LLM tests only when secrets and quotas allow; otherwise may skip documented markers |

## Functional Requirements

### Prompt structure

**FR-001 (Must)** — Assembled system and task content  
**Given** a configuration that includes mandatory **role/persona** text and zero or more optional parts (context/background, instructions/task, rules/constraints, output format, examples), **when** the Runnable is invoked with a user message (or messages per FR-009), **then** the module composes prompts such that role/persona is always included and each provided optional section appears exactly once under the chosen format strategy (XML or Markdown per FR-003), omitting absent sections without placeholder gaps that could be mistaken for content.

**FR-002 (Must)** — Role/persona required  
**Given** a configuration with empty or missing role/persona, **when** the factory is called, **then** creation fails fast with an error that identifies the missing required field.

**FR-003 (Must)** — XML or Markdown template modes  
**Given** a caller-selected template mode `xml` or `markdown`, **when** prompts are assembled, **then** section boundaries are explicit and unambiguous for that mode (XML: **canonical element local names** per **XML template pattern (MVP)** in **Data & Interfaces**; Markdown: **`##`-prefixed headings** per **Markdown template pattern (MVP)**), and switching modes preserves the same logical sections.

**FR-004 (Could)** — Section ordering stability  
**Given** XML or Markdown mode, **when** multiple optional sections are present, **then** sections appear in deterministic order documented by the API (recommended: role → context → instructions → rules → output format → examples). **MVP note:** Order is asserted indirectly via structural tests in VC-002 and VC-003 when multiple sections are present; no separate snapshot is required solely for ordering.

### Injectability & agent modes

**FR-005 (Must)** — Injected chat model abstraction  
**Given** caller-provided ChatModel or equivalent runnable interface that supports message-based completion for the graphs built by this module (see Data & Interfaces), **when** the factory builds any supported mode (minimal / ReAct / ReAct + reflection when `reflection_instructions` is set), **then** network calls route only through injected dependencies supplied by caller (aside from invoking tools callbacks into caller-specified implementations).

**FR-006 (Must)** — Minimal LLM Runnable  
**Given** `agent_mode` is **`minimal`** per **Data & Interfaces** and messages input, **when** Runnable is invoked, **then** the **primary phase** performs exactly one model generation step (no tool nodes; no tool loop) and yields output per Runnable I/O contract (MVP: assistant text plus status field per **FR-008** on success vs error paths). **When** reflection is configured and **BR-006** permits, **at most one** additional reflection LLM delegation runs after the primary step (**FR-010**). Observable delegation counts follow **VC-015**.

**FR-007 (Must)** — ReAct Runnable with tools  
**Given** `agent_mode` is **`react`** and a non-empty list of callable tools conforming to the module’s documented tool typing, **when** the model emits a tool invocation, **then** the graph executes the tool via LangGraph-supported tool nodes or equivalent semantics, feeds results back into the loop, repeats until termination per FR-008, **and does not expose provider-specific credentials inside the core graph logic.**

**FR-008 (Must)** — Completion status and ReAct termination  
**Given** `agent_mode` is **`minimal`**, **when** the primary generation step completes successfully **or** execution errors per **BR-004** occur, **then** the Runnable completes with an observable **`completion_status`** field set to **`"success"`** on normal completion or **`"error"`** on explicit error (iteration cutoff is **not** applicable in minimal mode; see **Data & Interfaces** for the full vocabulary).  
**Given** `agent_mode` is **`react`**, **when** the model returns a terminal response without further tool requests, **or** `max_react_iterations` is reached per configuration, **or** execution errors per **BR-004** occur, **then** the Runnable completes with **`completion_status`** set to **`"success"`**, **`"max_iterations"`**, or **`"error"`** respectively (see Verification).

**FR-009 (Should)** — Input message channel  
**Given** each mode, **when** caller supplies input as a structured thread (list/message objects), **then** the graph prepends the assembled prompt as a single **`SystemMessage`** at position 0 of the effective message list before the model call; if the caller's input thread already contains a `SystemMessage` at position 0, the assembled prompt **replaces** it (not appended). Role/persona content must not be duplicated into any `HumanMessage`/user-role turn unless explicitly requested by a documented API extension. The effective message list passed to the injected model is therefore: `[SystemMessage(assembled_prompt), *caller_human_and_ai_turns]`.

**FR-015 (Must)** — Agent mode vs tools consistency  
**Given** `agent_mode` is **`react`** and the tools collection is empty (length zero), **when** the factory validates configuration, **then** creation fails fast with an error that identifies the tools list as insufficient for ReAct mode (callers must set **`minimal`** when no tools are needed).  
**Given** `agent_mode` is **`minimal`** and the tools collection is non-empty (length > 0), **when** the factory validates configuration, **then** creation fails fast with an error that identifies tools as incompatible with minimal mode.

**FR-016 (Should)** — User message emptiness  
**Given** invocation with zero user-role messages in the thread after merge (or explicitly empty user text per documented schema), **when** the Runnable runs, **then** the graph does not silently fabricate placeholder user content; the model is called with the system-assembled prompt and whatever turns the caller supplied (which may be none), and providers that reject empty user input surface their error via **BR-004**.

**FR-017 (Should)** — Empty model output handling  
**Given** the injected model returns a structurally valid response whose text content is empty or `None`, **when** the Runnable produces its output, **then** the output `text` field is the empty string `""` (not `None`); `completion_status` is `"success"` if no error occurred (the model's choice to return empty text is not itself an error); and the behavior is documented so callers can implement their own empty-response guards at the call site.

**FR-018 (Must)** — `max_react_iterations` factory validation  
**Given** `agent_mode` is **`react`** and `max_react_iterations` is an integer **≤ 0** or **> 500**, **when** the factory validates configuration, **then** creation fails fast with an error that identifies `max_react_iterations` or the allowed bounds (**1–500** inclusive).  
**Given** `agent_mode` is **`minimal`** and `max_react_iterations` is passed as an explicit **non-`None`** value, **when** the factory validates configuration, **then** creation fails fast with an error that identifies `max_react_iterations` as incompatible with **`minimal`** mode.

### Reflection

**Reflection preconditions (normative)** — The **primary phase** is: in **minimal** mode, the single LLM generation step; in **ReAct** mode, the tool loop ending in a **normal completion** status (FR-008: model returns a terminal assistant message without requesting further tools). The **provisional output** is that terminal assistant message (or minimal mode’s assistant message).

**FR-010 (Should)** — Optional reflection instructions gate reflection  
**Given** configuration with `reflection_instructions` set to **`None`** (or omitted within the documented factory semantics), **when** the Runnable is built or run, **then** no reflection subgraph is present and behavior matches **FR-007** (when `agent_mode` is **`react`**) or **FR-006** (when **`minimal`**) only (no reflective step observable per **VC-015** / **VC-007**).  
**Given** configuration with **`reflection_instructions` supplied as a stripped non-empty string**, **when** the primary phase completes in a state where **BR-006** allows reflection, **then** the graph runs **exactly one** reflection step: a second LLM call that receives the provisional output plus `reflection_instructions`, and the Runnable’s final output reflects the reflection result (revised assistant text or documented merge policy).  
**Given** the primary phase ends in a state where **BR-006** forbids reflection, **when** the Runnable completes, **then** no reflection LLM call occurs and the result matches the primary phase outcome and status (**VC-007**).

### Public API shape

**FR-011 (Must)** — Factory returns Runnable  
**Given** any supported configuration that passes validation, **when** the factory completes successfully, **then** the returned value is typed and documented as a LangGraph **Runnable** (compiled graph) implementing standard Runnable methods required by the project’s minimum supported LangGraph version.

**FR-012 (Should)** — Multi-service packaging  
**Given** the module is installed as a normal Python dependency, **when** two different services import it and pass different injected models, **then** there is no global mutable provider state that forces a single vendor at process level (dependency remains per Runnable instance/graph).

### Testing

**FR-013 (Must)** — Real LLM functional examples  
**Given** documented environment prerequisites (credentials, model names), **when** testers run integration tests labelled for real inference, **then** at least **three distinct functional scenarios** execute against a live model: minimal single-call completion, multi-step ReAct scenario with ≥1 genuine tool invocation, reflection scenario when `reflection_instructions` is non-`None` (skipped as a documented whole if prerequisites absent). Expected outputs must be asserted observably within tolerance defined under VCs without embedding implementation details of provider-specific wire formats inside assertions.

### Documentation

**FR-014 (Should)** — Usage documentation  
**Given** typical service integration, documentation lists parameters (factory arguments), message schema, tool contract, XML vs Markdown selection, error matrix, and how to run real-LLM tests safely in CI or locally.

## Business Rules

**BR-001** — Tool failure handling: if a tool raises an exception or returns an error payload defined by the tool contract, the graph must surface an error state or error message per FR-008 and must not enter an infinite loop without max-iterations. **Rationale**: operational safety in multi-service usage. **Exceptions**: none for production defaults; tests may use controlled fake tools.

**BR-002** — Optional sections: Optional prompt sections when absent must not be rendered as empty labeled blocks that resemble intentionally blank instructions unless configuration explicitly chooses “preserve labels.” **Default**: omit absent sections entirely. **Rationale**: avoids confusing prompts and keeps token use predictable. **MVP**: only the default (omit absent sections) is required; an explicit “preserve labels” mode is **post-MVP** unless pulled forward by an implementing issue.

**BR-003** — Deterministic configuration: Aside from stochastic model sampling, constructing the Runnable from the same configuration and injected dependencies yields the same graph shape. **Rationale**: debuggability across services.

**BR-004** — Model invocation errors: Networking or provider errors from the injected model must propagate with original cause preserved (exception chaining or `.errors` observable), not swallowed. **Rationale**: observability downstream.

**BR-005** — Reflection enablement derives only from **`reflection_instructions`**: there is no separate `reflection_enabled` flag—**`None` means off**; a **provided string** triggers reflection path only after stripping to non-empty (**empty or whitespace-only** after strip is invalid at factory time with an error identifying reflection instructions—same rationale as rejecting unusable persona text). **Rationale**: avoids redundant toggles drifting out of sync. **Exceptions**: none.

**BR-006** — Reflection run vs skip: When `reflection_instructions` is valid and non-`None`, reflection **runs** only if the primary phase completed with **`"success"`** status (FR-008). Reflection **must not run** when the Runnable finishes with **`"max_iterations"`** (max iterations exhausted before a terminal message), **`"error"`** status from model/provider failure (**BR-004**), or **tool failure / surfaced tool error** path that ends the run per **BR-001** (no second LLM “reflection” call in those cases). If an error occurs **during the reflection LLM call itself**, it propagates per **BR-004** (original cause preserved, `completion_status` set to `"error"`) and the graph does **not** silently fall back to the primary output. **Rationale**: avoids revising outputs that are already known to be partial or failed; error transparency applies symmetrically to the reflection step. **Exceptions**: none.

**BR-007** — Logging hygiene: Default logging or diagnostic hooks shipped with the module must not print full assembled prompts, tool arguments, or model responses at **INFO** or less verbose levels; opt-in debug may document redaction. **Rationale**: reduces accidental PII/secret leakage in shared services. **Measurable**: documented log-level contract + VC-022 spot check.

## Non-Functional Requirements

**NFR-001** — **Python baseline**: Runs on documented minimum Python patch range (assume **≥3.10** unless superseded during implementation); CI must compile/lint/tests on declared versions. Measurable: **VC-018** passes on each matrix entry.

**NFR-002** — **Dependency pinning policy**: Upper bounds or lockfile documented for LangGraph/langchain-core-compatible stack; semver policy for major bumps stated in changelog. Measurable: **VC-019** clean install from VCS-pinned lock/constraints.

**NFR-003** — **Latency overhead** (exclusive of model/tool): Graph orchestration overhead for minimal mode median **≤ 50 ms additional wall time versus** an equivalent standalone single-invocation wrapper script in local CI microbenchmark, measured on the **declared CI runner class** (documented in the benchmark target file); excludes network. If the declared runner class changes, the benchmark target file must be updated and re-validated before merging. Measurable: **VC-020** microbenchmark job — this job is **required** (not skippable) when running on the declared machine class; it may be skipped only when running on a demonstrably different hardware class (e.g. an ARM dev laptop vs an x86 CI runner), with that exception documented in the job definition.

**NFR-004** — **Test isolation**: Real-LLM tests must be opt-in (env var or pytest marker) so default CI without secrets remains green. Measurable: default `pytest` without markers completes without network.

**NFR-005** — **Public API stability**: Major version bump required for removal or backward-incompatible change to factory signatures or Runnable input/output contract. Measurable: **VC-021** release policy plus semantic versioning tag and documented migration note when applicable.

**NFR-006** — **LangGraph floor**: The package declares a minimum **langgraph** (and compatible **langchain-core**) version range in project metadata; CI installs against that floor plus current lock upper bound. Measurable: version spec visible in packaging metadata and verified in **VC-019**.

**NFR-007** — **Concurrent use of one Runnable**: The module does **not** guarantee that concurrent `.invoke` / `.ainvoke` (or overlapping batch entries) against the **same compiled Runnable instance** is safe across threads or async tasks; callers **must** serialize invocations per instance or use separate compiled graphs for parallel work unless a future release documents stronger guarantees. Measurable: **VC-025**.

## Data & Interfaces

### Agent mode and tools (normative)

- `agent_mode: Literal["minimal", "react"]` — selects graph shape: **`minimal`** compiles the single-call graph (**FR-006**); **`react`** compiles the tool loop (**FR-007**). This field is the single source of truth for minimal vs ReAct; there is no inferred mode from “whether tools were passed.”
- `tools`: a **sequence** (e.g. list) of tool callables **or** an empty sequence / omitted parameter per the concrete factory signature—**normative pairing**:
  - **`minimal`**: tools **must** be empty or omitted; non-empty → factory validation error (**FR-015**).
  - **`react`**: tools **must** be non-empty after validation; empty → factory validation error (**FR-015**).
- `max_react_iterations` applies only when `agent_mode` is **`react`**; passing it (as a non-`None` explicit value) with `agent_mode` **`minimal`** is a **factory validation error** (**FR-018**; same fast-fail rationale as FR-015). Omitting it or passing `None` with `minimal` is permitted and has no effect.

### Prompt configuration (logical)

- `role_persona: str` (required, non-empty after strip)
- `context_background: str | None`
- `instructions_task: str | None`
- `rules_constraints: str | None`
- `output_format: str | None`
- `examples: str | None`
- `template_mode: Literal["xml", "markdown"]`
- `reflection_instructions: str | None` — **`None`** means reflection is **disabled**; **non-`None`** means reflection is **enabled** *after validation*: if stripping yields an empty string, the factory rejects with an explicit validation error (**BR-005**). No parallel boolean flag (`reflection_enabled`) exists.
- Operational limits (see **Agent mode and tools**): integer `max_react_iterations` with **documented default 50**, **minimum allowed 1** (factory rejects ≤ 0), **maximum allowed 500** (factory rejects > 500) when `agent_mode` is **`react`** (**FR-018**, **VC-029**); callers tune per workload. Passing an explicit non-`None` value with `agent_mode` **`minimal`** is a factory validation error (**FR-018**, **VC-030**; see above).

### Completion status vocabulary (normative)

The **`completion_status`** field in the Runnable output (FR-008) uses the following string literals. Implementations **must** use these exact values; no additional status values are defined for MVP.

| Value | Meaning | Applicable modes |
|-------|---------|-----------------|
| `"success"` | Primary phase (and reflection, if run) completed normally; final assistant text is present | `minimal`, `react` |
| `"max_iterations"` | `max_react_iterations` exhausted before the model produced a terminal message without tool requests | `react` only |
| `"error"` | Model/provider error (BR-004), tool failure surfaced per BR-001, or reflection-step error propagated per BR-006 | `minimal`, `react` |

### XML template pattern (MVP)

- Assembled XML uses **these exact element local names**, one element per present logical section, in deterministic document order: **`role`**, **`context`**, **`instructions`**, **`rules`**, **`output_format`**, **`examples`** — mapping **1:1** to `role_persona`, `context_background`, `instructions_task`, `rules_constraints`, `output_format`, and `examples` respectively.
- Example (illustrative only; absent sections are omitted, not empty placeholders — **BR-002**):  
  `<role>…</role><context>…</context><instructions>…</instructions><rules>…</rules><output_format>…</output_format><examples>…</examples>`  
  Implementations may insert negligible whitespace between sibling elements if documented; **VC-002** validates present sections via parse against these names and order.
- A single enclosing root element is **not required** for MVP unless the implementation documents one consistently in API docs.

### Markdown template pattern (MVP)

- Section titles use **level-2 Markdown headings**: `## Role`, `## Context`, `## Instructions`, `## Rules`, `## Output Format`, `## Examples` (exact labels documented in implementation; logical mapping 1:1 with prompt configuration fields).
- A single blank line separates sections; optional `---` rule between sections is **not required** for MVP (tests use heading boundaries only in **VC-003**).

### Minimum stack versions

- **Declared floor**: `langgraph >= 0.2`, `langchain-core >= 0.3` (compatible pair). The implementation may tighten these to a narrower compatible range in the lock file, but packaging metadata must not declare a lower floor than these values (**NFR-006**).
- Implementation README lists the LangChain **message types** (`SystemMessage`, `HumanMessage`, `AIMessage`, `BaseMessage`) expected on the Runnable boundary so **FR-009** interop stays explicit.

### Injectable LLM dependency (logical surface; no SDK names required in VC)

Caller supplies an object exposing at minimum:

- Synchronous/asynchronous invocation compatible with the graph’s invocation style for message lists
- Configurable sampling parameters delegated to caller at construction time when needed

Conformance is validated by compiling the graph successfully and exercising VCs plus provider-specific shim tests enumerated in assumptions.

### Tool interface

Tools are callables exposing name, schema or structured argument description compatible with LangGraph tool binding conventions as documented by the implementing package; callers register tools at factory time.

### Runnable I/O contract

- Input: Structured messages object or dict form documented by the concrete package (alignment with LangGraph `RunnableConfig` threading optional inputs where needed).
- Output (**MVP**): Structured object containing at minimum final assistant **text** (string, may be empty if the model returns no content — see FR-017) plus **`completion_status`** string field using the normative vocabulary defined in **Completion status vocabulary** (`"success"` | `"max_iterations"` | `"error"`). Both `minimal` and `react` use this same vocabulary. **`include_tool_trace`** and streamed deltas are **post-MVP** (see Resolved decisions under Open Questions) unless promoted by implementation plan.
- Concurrency: See **NFR-007**; same-instance parallel invocations are a caller concern unless documented otherwise.

## Verification Criteria

**VC-001: Role required**  
Scenario: Missing role persona. Input/State: Factory called with whitespace-only role. Expected Result: Raised validation error referencing role/persona. Failure Mode Covered: FR-002.

**VC-002: XML assembly**  
Scenario: All optional sections present in XML mode. Input/State: Full prompt config with template_mode=`xml`. Expected Result: Serialization contains only the **MVP XML element names** — **`<role>`**, **`<context>`**, **`<instructions>`**, **`<rules>`**, **`<output_format>`**, **`<examples>`** — for the sections that are present, in **documented deterministic order** (same as **XML template pattern (MVP)**); boundaries validated by structural parse or snapshot; absent sections omitted (**BR-002**). Failure Mode Covered: FR-001, FR-003, BR-002.

**VC-003: Markdown assembly**  
Scenario: Minimal optional sections in Markdown mode. Input/State: Role only plus instructions. Expected Result: Boundaries observable via **`## Role`** / **`## Instructions`** (and sibling headings when present); absent sections omitted. Failure Mode Covered: FR-003, BR-002.

**VC-004: Minimal real LLM**  
Scenario: Single completion. Input/State: Real LLM env present; Runnable built with `agent_mode` **`minimal`**; optional thin client wrapper counting model delegations permitted if it forwards to the provider without altering semantics. Expected Result: Non-empty assistant message; observable **delegated completion count** equals **one** for the primary phase (**VC-015**) and **without** `reflection_instructions` does not invoke a reflection pass. Assertions use provider-agnostic observables (**FR-013**), not HTTP wire dumps. Failure Mode Covered: FR-005, FR-006, FR-008, FR-013.

**VC-005: ReAct real LLM tool run**  
Scenario: Tool-augmented flow. Input/State: `agent_mode` **`react`**; a tool observable by side effect returns deterministic canned data; prompt requires using tool to answer uniquely. Expected Result: Tool executes at least once; final answer cites tool-derived fact deterministically verified; completion status is normal completion unless scenario targets cutoff/error. Failure Mode Covered: FR-007, FR-008, BR-001.

**VC-006: Termination iterations**  
Scenario: Max iterations exhaustion. Input/State: `agent_mode` **`react`** with artificially low iteration cap forcing cutoff **before** a terminal assistant message when paired with prompts/model stub that always requests tools first. Expected Result: Runnable completes with **`completion_status`** exactly **`"max_iterations"`** (normative vocabulary — **Completion status vocabulary**), not hung—and **reflection does not run** when `reflection_instructions` is otherwise set (**BR-006**). Failure Mode Covered: FR-008, BR-006.

**VC-007: Reflection pathway**  
Scenario: Reflection only when instructions provided and BR-006 allows. Input/State: Real LLM; `reflection_instructions` is a stripped non-empty string versus run with **`None`**; prompts elicit normal completion without forced cutoff/errors. Expected Result: With instructions set under those conditions, **delegated completion count** increases by one versus equivalent run (`None`) after primary phase (**VC-015**) and qualitative or bounded assertion shows revised/refined assistant text versus skipping reflection case. With **`None`**, no reflection LLM delegation occurs. Separate **offline** fixture (stub model) verifies iteration-cutoff completes **without** extra reflection delegation when instructions are non-`None` (**BR-006** tie-in). Failure Mode Covered: FR-010, BR-005, BR-006.

**VC-008: Factory returns Runnable semantics**  
Scenario: Compiled graph exposes Runnable methods. Input/State: Successful factory call. Expected Result: Value supports `.invoke`; async path supports `.ainvoke`. Failure Mode Covered: FR-011.

**VC-009: Multi-graph independence**  
Scenario: Parallel instances. Input/State: Two graphs with differing injected mocks recording invocations independently. Expected Result: No crossed global state affecting parameters. Failure Mode Covered: FR-012.

**VC-010: Prompt mode switch parity**  
Scenario: Same semantics across markup modes. Input/State: Identical semantic sections for XML vs Markdown runs with stubbed deterministic model verifying composed system text shape difference only—not semantic loss. Expected Result: Both runs include required instructions fact when provided. Failure Mode Covered: FR-001, FR-003.

**VC-011: Reflection instructions empty after strip**  
Scenario: Caller passes whitespace-only reflection text. Input/State: Factory called with `reflection_instructions` as `"   "` or `"\n"` (non-`None`). Expected Result: Factory raises validation error identifying reflection instructions; no Runnable constructed. Failure Mode Covered: BR-005.

**VC-012: Provider error propagation**  
Scenario: Injected stubbed model raises network-like error mid-call. Expected Result: Raised error observable with chaining/cause semantics preserved across graph boundary without silent retry unless configured/documented separately. Failure Mode Covered: BR-004.

**VC-013: Tool exception handling**  
Scenario: Tool intentionally raises structured error. Expected Result: Graph surfaces failure or structured error continuation per BR-001; does not infinite loop absent further tool calls unless misconfigured deliberately with max iterations asserting stop. Failure Mode Covered: BR-001.

**VC-014: Default tests without network**  
Scenario: Plain pytest default run. Expected Result: Completes offline; skips real-LLM tests unless marker enabled per NFR-004. Failure Mode Covered: NFR-004.

**VC-015: Step / delegation observability (MVP)**  
Scenario: Distinguish single-step minimal vs multi-step ReAct vs optional reflection add-on. Input/State: **Primary signal** is a **wrapper or spy around the injected chat model** counting `invoke`/`ainvoke` delegation per run (recommended for deterministic offline tests); real-LLM tests combine behavioral observables (**VC-004**, **VC-005**, **VC-007**) **without inspecting provider transports**. Optionally, tests may additionally consume LangGraph `astream_events` (or successor API) filtered to chat-model completion events **if enabled in LangGraph baseline**—secondary to wrapper counts. Expected Result: Documented assertion strategy for step counts satisfies **VC-004**, **VC-005**, **VC-006**, **VC-007** distinctions. Failure Mode Covered: FR-006, FR-007, FR-010.

**VC-016: Message merge / no duplicate persona**  
Scenario: Split system vs user channel. Input/State: Runnable built per mode with role/persona and optional sections; deterministic stub captures effective message list bound to graph. Expected Result: Assembled persona and optional sections appear in designated **system** fields only; newest **human**/`user` turns do **not** re-embed the full `role_persona` verbatim (validated by substring containment check or structured field parity per implementation docs—no hidden duplication defaults). Failure Mode Covered: FR-009.

**VC-017: Deterministic graph shape**  
Scenario: Repeated compile. Input/State: Same factory kwargs and logically identical injected mock dependencies compiled twice cold. Expected Result: Graph structure parity per documented comparator (e.g., sorted compiled graph node names plus sorted directed edges exported via LangGraph introspection/`get_graph()`), ignoring volatile runtime-only identifiers **if documented**. Failure Mode Covered: BR-003.

**VC-018: Python version matrix**  
Scenario: Supported interpreters. Input/State: CI job matrix entries listed for **Python ≥3.10** (**NFR-001** includes at minimum 3.10 and two newer minors or policy stated in README). Expected Result: Lint/unit suite passes offline on each listed Python version branch. Failure Mode Covered: NFR-001.

**VC-019: Reproducible dependency install & declared floors**  
Scenario: Locked install surfaces. Input/State: Workflow installs from repo **constraints lockfile/poetry.lock/uv.lock** (project choice) pinned in VCS (**NFR-002**); packaging metadata declares **minimum** langgraph/langchain-core-compatible floor (**NFR-006**). Expected Result: Clean install resolves without dependency conflicts **and** version floor strings match changelog policy for majors. Failure Mode Covered: NFR-002, NFR-006.

**VC-020: Minimal-mode orchestration overhead**  
Scenario: Microbenchmark parity. Input/State: Identical deterministic stub chat model executes minimal runnable vs stripped-down standalone script invoking the same stub once (same workspace, declared CI runner class). Expected Result: Median overhead **≤50 ms** per **NFR-003**, excluding network; result recorded in the benchmark target file alongside the declared machine class. Job is required on the declared runner; may be skipped only on a documented different hardware class with an explanatory note in the job definition. Failure Mode Covered: NFR-003.

**VC-021: Semver governance**  
Scenario: Stability policy. Input/State: Release documentation / changelog process review. Expected Result: Project documents that factory + Runnable schema breaking changes imply **major** semver (**NFR-005**) and links migration notes PR template. Automated check optional (tag vs changelog)—documented expectation suffices for MVP milestone. Failure Mode Covered: NFR-005.

**VC-022: Default logging hygiene**  
Scenario: Log levels. Input/State: Default logger configuration packaged with library; typical happy-path invocation. Expected Result: **INFO**/`WARNING`/`ERROR` pathways do **not** emit full assembled prompts, raw tool payloads, or model outputs (documented allowance for short opaque IDs only); **verbose** diagnostics that leak content require explicit opt-in. Verified by README contract + offline test asserting default logger verbosity or guarded calls. Failure Mode Covered: BR-007.

**VC-023: ReAct empty tools rejected**  
Scenario: Misconfiguration guard. Input/State: `agent_mode` **`react`** with zero tools. Expected Result: Factory validation error referencing tools list / mode mismatch (**FR-015**); no runnable returned. Failure Mode Covered: FR-015.

**VC-024: Empty user thread behavior**  
Scenario: No synthetic user filler. Input/State: Invoke with message thread containing system merge per FR-009 but **no** `HumanMessage`/`user` role content (or empty string user content if schema allows), using stub model that accepts call. Expected Result: Graph does not inject hidden placeholder user text without documentation; stub receives call matching **FR-016** contract—documented expectation (either provider error bubbled via **BR-004** if stub rejects, or single completion proceeds with system-led prompt only). Failure Mode Covered: FR-016.

**VC-025: Concurrency contract documented**  
Scenario: API reference completeness. Input/State: Published factory and Runnable documentation (README and/or docs build artifact). Expected Result: **NFR-007** is stated explicitly—concurrent use of the same Runnable instance is not guaranteed safe unless a future release says otherwise; callers must serialize or use separate graphs. Failure Mode Covered: NFR-007.

**VC-026: Integration documentation completeness**  
Scenario: Consumer onboarding. Input/State: CI or release checklist runs the project’s documentation build or equivalent (e.g. `mkdocs build`, Sphinx, or link check on README sections—**project choice**). Expected Result: Docs include factory parameters (including **`agent_mode`** and **`tools`** rules), message schema, tool contract, XML vs Markdown selection, completion **status** / error matrix, opt-in real-LLM test instructions, and **NFR-007** concurrency note (**FR-014**). Failure Mode Covered: FR-014.

**VC-027: Minimal mode rejects non-empty tools**  
Scenario: Misconfiguration guard. Input/State: `agent_mode` **`minimal`** with a non-empty tools list. Expected Result: Factory validation error identifying tools as incompatible with minimal mode (**FR-015**); no Runnable returned. Failure Mode Covered: FR-015.

**VC-028: Empty model output handling**  
Scenario: Model returns empty text. Input/State: Stub model that returns a structurally valid response with empty string or `None` text content; both `minimal` and `react` modes. Expected Result: Runnable output `text` field is `""` (not `None`); `completion_status` is `"success"`; no exception is raised by the graph itself. Failure Mode Covered: FR-017.

**VC-029: max_react_iterations out of range (react)**  
Scenario: Iteration limit outside allowed bounds. Input/State: `agent_mode` **`react`** with valid non-empty tools; `max_react_iterations` set to **0**, a **negative** integer, or **501** (or any value **> 500**). Expected Result: Factory raises validation error identifying `max_react_iterations` or allowed bounds (**1–500**); no Runnable constructed. Failure Mode Covered: FR-018.

**VC-030: max_react_iterations incompatible with minimal**  
Scenario: Minimal mode rejects explicit iteration parameter. Input/State: `agent_mode` **`minimal`**; `max_react_iterations` supplied as an explicit **non-`None`** value (e.g. `50`). Expected Result: Factory raises validation error identifying `max_react_iterations` as incompatible with **`minimal`**; no Runnable constructed. Failure Mode Covered: FR-018.

Coverage matrix (must satisfy before “ready”):

| ID | Covers |
|----|--------|
| VC-001 | FR-002 |
| VC-002, VC-003 | FR-001, FR-003, BR-002, FR-004 (indirect) |
| VC-004 | FR-005, FR-006, FR-008, FR-013 |
| VC-005, VC-006 | FR-007, FR-008, BR-001, BR-006, FR-013 |
| VC-007 | FR-010, BR-005, BR-006, FR-013 |
| VC-011 | BR-005 |
| VC-008 | FR-011 |
| VC-009 | FR-012 |
| VC-010 | FR-001, FR-003 |
| VC-012 | BR-004 |
| VC-013 | BR-001 |
| VC-014 | NFR-004 |
| VC-015 | FR-005, FR-006, FR-007, FR-010 |
| VC-016 | FR-009 |
| VC-017 | BR-003 |
| VC-018 | NFR-001 |
| VC-019 | NFR-002, NFR-006 |
| VC-020 | NFR-003 |
| VC-021 | NFR-005 |
| VC-022 | BR-007 |
| VC-023, VC-027 | FR-015 |
| VC-029 | FR-018 |
| VC-030 | FR-018 |
| VC-024 | FR-016 |
| VC-025 | NFR-007 |
| VC-026 | FR-014 |
| VC-028 | FR-017 |

## Resolved decisions

- **Agent mode (v0.4):** Explicit `agent_mode` **`minimal` | `react`** in factory configuration (**Data & Interfaces**); tools list must be empty for **`minimal`** and non-empty for **`react`** (**FR-015**). `max_react_iterations` applies only to **`react`**; passing an explicit non-`None` value with **`minimal`** is a **factory validation error** (v0.5).
- **Markdown template (OQ‑3):** Level-**2** headings per **Markdown template pattern** section; decorative `---` separators optional later.
- **Optional trace/streaming/temperature (OQ‑2):** **`include_tool_trace`**, streamed token APIs, persisted checkpoint resume, and factory-owned **temperature** are **post‑MVP**; callers tune sampling **on injected models**; **`astream_events`** may supplement tests but wrapper counts remain canonical (**VC-015**).
- **Structured JSON output (OQ‑5):** **Not** required for MVP; Runnable returns plain assistant **text** plus **status** fields (**FR-008**); JSON enforcing modes stay future work unless adopted explicitly.

## Open Questions

1. Minimum number of vendors to ship first-class adapters for (beyond abstract injection surface)?  

2. CI strategy for secrets and daily spend guards on real-LLM tests (manual workflow vs scheduled job vs provider sandbox keys).  

## Assumptions

- **LangGraph** is the mandated orchestration layer; callers accept LangGraph versioning constraints chosen by maintainer within semver policy (NFR-002).  
- “Runnable” denotes the compiled LangGraph artifact commonly returned by `.compile()` patterns in LangGraph documentation; if library naming shifts, API doc will alias without breaking FR-011 intent.  
- At least one concrete adapter (e.g. OpenAI-compatible or Anthropic) will exist in tests to satisfy FR-013 even if not bundled as primary code—tests may live in `tests/integration_real`.  
- Real-LLM tests may tolerate moderate assertion flexibility (semantic consistency checks) unlike golden-byte comparison to provider payloads.  

## Changelog

| Version | Date | Notes |
|---------|------|-------|
| 0.1 | 2026-05-08 | Initial draft |
| 0.2 | 2026-05-08 | Reflection: enable implicitly from non-`None` `reflection_instructions` only; remove `reflection_enabled`; add BR-005 and VC-011 empty-strip validation |
| 0.3 | 2026-05-08 | Spec review remediation: BR-006/FR-010 reflection rules; FR-015/FR-016; BR-007 + NFR-006; finalized VC-015 observability; new VCs 016‑024 + matrix; Markdown MVP pattern; runnable output/status; resolved OQ‑2/3/5 |
| 0.4 | 2026-05-08 | Explicit `agent_mode` + tools pairing; FR-006/007/008/010 aligned; FR-015 symmetric minimal/react validation; NFR-007 + VC-025 concurrency; FR-014 + VC-026 docs; VC-027; matrix adds FR-005, FR-014, NFR-007 |
| 0.5 | 2026-05-08 | Spec review remediation: completion status vocabulary enumerated (`"success"` / `"max_iterations"` / `"error"`) in normative table + propagated to FR-008 and I/O contract; `max_react_iterations` lower bound (≥1) + minimal-mode rejection decided (factory error); FR-009 system message channel specified (`SystemMessage` at position 0, replaces existing); minimum stack floors declared (`langgraph ≥ 0.2`, `langchain-core ≥ 0.3`); BR-006 reflection error propagation clause; FR-017 + VC-028 empty model output; NFR-003/VC-020 benchmark skip escape hatch removed; FR-013 matrix coverage extended to VC-005 and VC-007 |
| 0.6 | 2026-05-08 | FR-018 + VC-029/VC-030 for `max_react_iterations` bounds and minimal-mode pairing; BR-006 ASCII status literals; VC-006 names `"max_iterations"` explicitly; **XML template pattern (MVP)** with canonical element names; VC-002 + FR-003 aligned to XML pattern |

---

**Next recommended step**: Run `/review-spec` again to confirm READY, then proceed to `/write-spec-plan`.
