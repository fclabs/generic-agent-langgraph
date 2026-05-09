# Specification: Unified agent generation and configuration resolution

| Field | Value |
|-------|-------|
| Version | 0.1 |
| Last Updated | 2026-05-09 |
| Status | Implemented |

**Changelog:** 0.1 — `agent_mode="auto"`, factory resolution after tools merge, tests route through `create_agent`, README/spec aligned (**BR-101**).

## Purpose

Callers today must keep `agent_mode` and `tools` manually aligned with the rules in **FR-015** (minimal implies no tools; ReAct implies non-empty tools). That duplication causes configuration errors and splits mental models between “what I pass” and “which graph runs.” This specification defines a **unified agent generation** path: a single factory entry builds the same compiled LangGraph **Runnable** as today, but **derives the effective agent mode from the arguments** when the caller chooses not to fix `agent_mode` explicitly, while preserving strict validation when mode and tools are both supplied. Service developers benefit from fewer invalid states; maintainers keep one dispatch path and a test suite that consistently exercises that path.

## Relationship to prior spec

Requirements in [Specification: Generic ReAct Agent (LangGraph)](./01-generic-react-agent.md) remain authoritative for prompt assembly, Runnable I/O, reflection, ReAct termination, and validation bounds (**FR-002**, **FR-006**–**FR-018**, **FR-009**, etc.) unless this document explicitly **supersedes** them. This document **extends** the factory behavior described under **FR-011** and the configuration model behind **FR-015** / **FR-018**.

## Scope

### In

- A **single documented public factory** (the same primary entry point already used for `create_agent`-style usage) that:
  - Accepts an agent configuration object plus injected model and optional tools override.
  - Applies the existing tools-override merge order (override replaces `config.tools` before validation).
  - **Resolves** `agent_mode` when it is omitted or set to a documented sentinel meaning “auto,” using the **effective tools list after merge**.
- **Explicit** `agent_mode` when supplied: behavior and errors remain aligned with **FR-015** and **FR-018** (no relaxation of minimal vs ReAct rules).
- **Auto-resolution rules** (normative; see Business Rules): deterministic mapping from effective tools length to mode when auto is selected.
- **Test suite updates**: all tests that build a compiled agent Runnable for **behavioral** assertions route through the unified factory, with narrow exceptions for tests that truly require graph-internal hooks (see NFR-020).
- Documentation updates (README / factory docstrings) describing explicit vs auto mode and merge order.

### Out

- New agent modes beyond **minimal** and **react**.
- Changing Runnable input/output schemas, `AgentOutput` fields, or system-message merge rules (**FR-009**).
- Automatic inference of tools from code or environment.
- Replacing `AgentConfig` with an unrelated configuration type; this spec extends the existing dataclass semantics.

## Actors

| Actor | Description | Permissions |
|-------|-------------|-------------|
| **Service developer** | Integrates the package and builds agents | Supplies `AgentConfig`, model, optional tools override; may omit mode for auto-selection |
| **Module maintainer** | Owns API and tests | Defines resolution rules, keeps factory as single dispatch |
| **CI / tester** | Runs pytest | Runs unit and integration tests; real-LLM tests follow existing markers |

## Functional requirements

**FR-101 (Must)** — Unified factory entry  
**Given** a validated resolved configuration and an injected model runnable, **when** the caller invokes the unified factory, **then** the returned value is a compiled graph Runnable with the same observable interface guarantees as **FR-011** (`.invoke` / `.ainvoke` at minimum).

**FR-102 (Must)** — Tools merge before resolution and validation  
**Given** optional tools override on the factory call, **when** configuration is processed, **then** the effective tools sequence is exactly the override when the override is not `None`, otherwise the sequence from the configuration object, and all mode and tool consistency checks use this effective sequence (same semantics as today’s factory merge).

**FR-103 (Must)** — Auto mode from effective tools  
**Given** the caller selects **automatic** agent mode per **BR-101**, **when** the effective tools sequence has length zero, **then** the resolved mode is **minimal**.  
**Given** the caller selects **automatic** agent mode, **when** the effective tools sequence has length ≥ 1, **then** the resolved mode is **react**.

**FR-104 (Must)** — Explicit mode unchanged  
**Given** the caller sets `agent_mode` to **minimal** or **react** explicitly (not automatic), **when** the factory validates configuration, **then** **FR-015** and **FR-018** apply unchanged to the explicit mode and effective tools (including all failure messages naming the same fields).

**FR-105 (Must)** — Auto mode and `max_react_iterations`  
**Given** automatic mode resolution yields **minimal**, **when** `max_react_iterations` is not `None`, **then** factory validation fails with an error identifying `max_react_iterations` as incompatible with **minimal** (same as **FR-018**).  
**Given** automatic mode resolution yields **react**, **when** `max_react_iterations` is set, **then** it must satisfy **1–500** inclusive or be `None` for the documented default (unchanged **FR-018**).

**FR-106 (Should)** — Discoverable configuration state  
**Given** a successful factory return, **when** a maintainer or debugger inspects the configuration object the factory used after merge and resolution, **then** the effective `agent_mode` is the resolved value (minimal or react), not “auto,” so logs and errors refer to a concrete mode.

**FR-107 (Must)** — Dispatch parity  
**Given** resolved mode **minimal**, **when** the factory completes, **then** the built graph matches the observable behavior contract of the minimal graph path (single primary phase per **FR-006**, same reflection gating per **FR-010**).  
**Given** resolved mode **react**, **when** the factory completes, **then** the built graph matches the observable behavior contract of the ReAct path (**FR-007**, **FR-008**).

## Business rules

**BR-101** — **Automatic mode** means: `agent_mode="auto"` on `AgentConfig` signals that the caller is not fixing the graph shape; the factory resolves this to `"minimal"` or `"react"` from the effective tools list after merge (see **Resolution note (implementation)**). **Rationale**: one unambiguous signal for inference. **Exceptions**: none.

**BR-102** — After resolution, **no** graph is built until the full validation suite for the resolved mode has run (prompt, tools, reflection string, iteration bounds). **Rationale**: same fail-fast guarantees as today. **Exceptions**: none.

**BR-103** — Automatic mode **never** selects a mode that contradicts the effective tools length: zero tools → minimal; non-zero → react. **Rationale**: removes the main source of FR-015 mismatch. **Exceptions**: none.

## Non-functional requirements

**NFR-101 (Must)** — Factory latency  
**Given** typical configuration sizes (≤ 50 tools, prompt fields each &lt; 1 MiB of text), **when** the unified factory runs, **then** wall time remains dominated by graph compilation as today, with **no** additional network I/O or model inference compared to the pre-unification factory path.

**NFR-102 (Must)** — Backward compatibility  
**Given** existing callers that pass explicit `agent_mode` **minimal** or **react** and never use automatic mode, **when** they upgrade to this version without code changes, **then** all validation outcomes and Runnable behavior remain observably the same for the same inputs (regression suite passes).

**NFR-020 (Must)** — Test coverage routing  
**Given** any new or updated test under `tests/` that asserts end-to-end Runnable behavior (invoke/ainvoke outcomes, status fields, message merge) for a supported mode, **when** the test obtains a compiled graph, **then** it uses the unified public factory unless the test file’s module docstring lists an approved exception naming a lower-level graph builder and the reason (e.g. isolating a single internal node).  
**Measurable**: `rg 'build_minimal_graph|build_react_graph' tests/` after the change set may only match (a) such documented-exception files or (b) the unified factory implementation re-export path if any.

## Data & interfaces

### Configuration

- **`AgentMode`**: literals `"minimal"` and `"react"`, plus input-only `"auto"` for automatic resolution (`Literal["minimal", "react", "auto"]` in code). Stored/runtime configuration after successful factory resolution uses only `"minimal"` | `"react"`.

- **`AgentConfig`**: gains or redefines the `agent_mode` field so callers may request automatic selection. Implementations **normalize** to concrete mode before graph construction and expose concrete mode on the object used for building (per **FR-106**).

- **Factory signature**: remains `create_agent(config, model, tools=None)` or equivalent documented name; optional `tools` override semantics unchanged (**FR-102**).

### Error vocabulary

- Validation errors remain `ValueError` naming fields as in **FR-002**, **FR-015**, **FR-018**, and reflection rules (**BR-005** in the parent spec).

## Verification criteria

**VC-101: Auto mode minimal**  
**Scenario**: Factory with automatic mode and empty effective tools.  
**Input/State**: `role_persona` valid; effective tools length 0; `max_react_iterations` is `None`.  
**Expected Result**: Factory succeeds; compiled Runnable behaves as minimal (e.g. single primary model delegation without tool loop in scenarios where tool loop would otherwise run).  
**Failure mode covered**: Wrong dispatch to ReAct.

**VC-102: Auto mode react**  
**Scenario**: Factory with automatic mode and non-empty effective tools.  
**Input/State**: Valid tool callables; effective tools length ≥ 1.  
**Expected Result**: Factory succeeds; Runnable exhibits ReAct loop semantics when the stub model requests tools (existing ReAct tests adapted).  
**Failure mode covered**: Wrong dispatch to minimal.

**VC-103: Explicit minimal with tools still rejected**  
**Scenario**: Explicit minimal, non-empty effective tools.  
**Input/State**: Same as current **VC-027**.  
**Expected Result**: `ValueError` naming `tools`.  
**Failure mode covered**: FR-015 regression.

**VC-104: Explicit react without tools still rejected**  
**Scenario**: Explicit react, empty effective tools.  
**Input/State**: Same as current **VC-023**.  
**Expected Result**: `ValueError` naming `tools`.  
**Failure mode covered**: FR-015 regression.

**VC-105: Auto minimal rejects max iterations**  
**Scenario**: Automatic resolution yields minimal; `max_react_iterations` is an integer.  
**Input/State**: Empty tools; `max_react_iterations=50`.  
**Expected Result**: `ValueError` naming `max_react_iterations`.  
**Failure mode covered**: FR-105 / FR-018.

**VC-106: Tools override participates in auto**  
**Scenario**: Config lists tools but factory override clears tools under automatic mode.  
**Input/State**: Automatic mode; config `tools` non-empty; `create_agent(..., tools=())`.  
**Expected Result**: Resolved mode is **minimal**; factory succeeds when other fields valid.  
**Failure mode covered**: Merge order / stale mode inference.

**VC-107: Tools override promotes to react under auto**  
**Scenario**: Config has empty tools; override supplies tools under automatic mode.  
**Input/State**: Automatic mode; `tools=[valid_tool]` passed to factory.  
**Expected Result**: Resolved mode is **react**; validation requires non-empty tools satisfied.  
**Failure mode covered**: Override not used for resolution.

**VC-108: Resolved mode observable**  
**Scenario**: Successful build under automatic mode.  
**Input/State**: Any passing case from VC-101 or VC-102.  
**Expected Result**: Post-factory configuration material used for the graph shows `agent_mode` as `"minimal"` or `"react"` only (no auto sentinel in resolved state), verifiable via a documented attribute or factory return adjunct if one exists; if none, verify indirectly via behavior parity tests.  
**Failure mode covered**: FR-106 ambiguity.

**VC-109: Test routing compliance**  
**Scenario**: Repository test suite after implementation.  
**Input/State**: Full `pytest` run.  
**Expected Result**: All behavioral tests use the unified factory per **NFR-020**; grep for direct `build_*_graph` in `tests/` matches only allowed exceptions.  
**Failure mode covered**: Drift back to multiple public construction paths.

**VC-110: Integration real-LLM scenarios**  
**Scenario**: Existing integration_real minimal, react, and reflection scenarios.  
**Input/State**: Same env prerequisites as **FR-013**.  
**Expected Result**: Each scenario obtains the Runnable via the unified factory (using explicit or automatic mode as appropriate); assertions unchanged in intent.  
**Failure mode covered**: Regression in production integration path.

## Open questions

1. **Public re-exports**: Should `__init__.py` export `create_agent` for discoverability? Currently `__all__` is empty; out of scope unless maintainers want a follow-up.

## Resolution note (implementation)

- **Automatic mode** is represented as `agent_mode="auto"` on `AgentConfig`. The factory merges tools, replaces `"auto"` with `"minimal"` or `"react"` from effective tool count, then runs the existing validation. Direct `AgentConfig.validate()` on `"auto"` raises `ValueError` naming `agent_mode`.

## Assumptions

- LangGraph compile and graph builder modules remain internal implementation details; the unified factory remains the primary integration surface for services.
- Benchmarks may continue to call `build_minimal_graph` for micro-benchmark isolation; **NFR-020** applies to `tests/` only unless benchmarks are later aligned voluntarily.
