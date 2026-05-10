# Specification: LangSmith tracing (observability)

| Field | Value |
|-------|-------|
| Version | 0.2 |
| Last Updated | 2026-05-10 |
| Status | Draft |
| Parent | [specs/01-generic-react-agent.md](./01-generic-react-agent.md) |

## Purpose

Operators and maintainers need **end-to-end visibility** into LLM calls and LangGraph execution for agents built with this library (`create_agent`, per **FR-011** from the parent spec). Today traces depend on implicit LangChain defaults and ad hoc environment setup. This specification makes **LangSmith** the **mandatory observability backend** for every repository workflow that performs **live** inference through LangChain-compatible chat models: credentials and project identity come from **environment variables** (typically a local **`.env`** file that is never committed), and trace data must **not** be suppressed by library code. LangSmith is chosen over alternative backends (OpenTelemetry exporters, custom sinks) because it is the native observability product for the LangChain/LangGraph stack used by this library, requiring no additional adapter code and offering first-class support for LangGraph graph spans.

## Scope

### In

- Environment-variable configuration surface for LangSmith (names, semantics, required vs optional fields) documented for **service developers** and **contributors**.
- Requirements on **`src/generic_agent/`**: must not disable or bypass LangChain/LangSmith tracing for compiled graphs returned by the public factory (**FR-011**).
- Requirements on **real LLM integration tests** (`tests/integration_real/`): when live inference runs, tracing must be **explicitly enabled** and **authenticated**, so runs are attributable to a configured LangSmith **project**.
- Requirements on **examples** and **USAGE/README**: how to supply tracing variables alongside provider keys (including `.env` as the recommended local pattern).
- Verification via **automated checks** where outcomes are unconditional (documentation presence, env precondition failures, static prohibition of tracing suppression). **Human-in-the-loop** verification in the LangSmith UI where an API-based assertion would require storing secrets in CI (split per **VC-103** / **VC-104**).

### Out

- Hosting, billing, retention policies, or RBAC configuration inside LangSmith itself.
- Replacing LangSmith with another trace backend (OpenTelemetry exporters, custom sinks); this spec targets **LangSmith only**.
- Guaranteeing traces for invocations that **never** call a LangChain-traced chat model (e.g. pure offline stubs with no tracing hooks): such paths produce **no LLM spans** by definition; the requirement is **no suppression** and correct configuration when a real model is used.
- Performance SLOs for trace ingestion latency beyond the measurable threshold in **NFR-100**.
- Benchmarks tracing documentation (deferred; not core to tracing correctness).

## Actors

| Actor | Description | Permissions |
|-------|-------------|-------------|
| **Service developer** | Embeds `generic_agent` in an application | Sets environment (including `.env`) for provider keys and LangSmith tracing variables; invokes compiled Runnables |
| **Contributor / CI maintainer** | Runs tests and examples | Sets or withholds secrets per workflow; must satisfy preconditions for **real LLM** runs |
| **Module maintainer** | Ships `generic_agent` | Keeps docs and integration tests aligned with this spec; avoids tracing-suppressing code in **In** scope |

## Functional Requirements

**FR-100 (Must)** — Documented LangSmith environment surface  
**Given** a reader of the repository's primary integration docs (**README** and **USAGE**), **when** they follow the "LangSmith tracing" section, **then** they find an explicit list of environment variables: tracing on/off flag, API key (tracing credential), project name, and optional endpoint override per **Data & Interfaces**, with semantics ("must be set for real LLM runs in this repo") and a **`.env` example block** showing tracing variables **alongside** provider keys without embedding real secrets.

**FR-101 (Must)** — Real LLM runs require tracing configuration  
**Given** `GENERIC_AGENT_REAL_LLM=1` (the canonical opt-in flag for live tests in this repository) and a test or documented procedure that invokes **`create_agent`** with a **live** LangChain chat model from **`tests/integration_real`** (per parent **FR-013** intent), **when** tracing mandatory variables per **Data & Interfaces** are **missing**, tracing is **explicitly disabled** via those variables, or the supplied `LANGCHAIN_API_KEY` value is rejected by LangSmith (HTTP 401/403 at ingestion time), **then** the test session **fails fast** before provider inference — in the case of a missing or disabled variable, immediately at fixture setup; in the case of an invalid credential, within one trace-submission attempt — with an error message that names **each missing or invalid tracing variable** (or states that tracing must not be disabled).  
**Given** the same live-test context with **all** mandatory tracing variables set to valid values and tracing enabled, **when** the Runnable completes a successful minimal invocation, **then** the process does not strip LangSmith/LangChain trace context such that the invocation would be intentionally invisible to LangSmith under normal network conditions.

**FR-102 (Must)** — Library must not suppress tracing  
**Given** the released package sources under **`src/generic_agent/`**, **when** a static verification step scans that tree, **then** there is **no** call site that disables LangChain/LangSmith tracing globally or per-graph for factory-built agents (see **VC-102** for the definitive prohibition list). **Inherited constraint:** tracing configuration remains compatible with **caller-injected models** (**FR-005**): the library does not force a vendor, but it also **must not** force tracing **off**.

**FR-103 (Must)** — Live invocation yields a LangSmith run  
**Given** mandatory tracing variables are set per **Data & Interfaces**, a LangSmith project named **`P`** matching **`LANGCHAIN_PROJECT`** (or equivalent documented variable), and a **live** chat model wired through **`create_agent`** in **minimal** or **react** mode, **when** **`invoke`** completes successfully with **`completion_status`** **`success`** (per parent **FR-008**), **then** within **120 seconds** after **`invoke`** returns, the LangSmith UI for project **`P`** lists **at least one new run/trace** captured during that invocation window (same wall-clock session), with **non-empty** graph/model-related content typical of LangGraph + chat model tracing for that stack version (human-verifiable per **VC-103**).

**FR-104 (Should)** — Examples align with `.env` workflow  
**Given** an example script documented as runnable with a **live** key, **when** the contributor reads that example's docstring or adjacent USAGE section, **then** instructions state that tracing variables should be loaded from the **same** `.env` (or environment) as the provider API key, referencing the canonical variable names from **Data & Interfaces**.

## Business Rules

**BR-100** — **Tracing credentials are secrets.** They MUST appear only in environment variables, secret managers, or ignored local files (e.g. `.env`), never in committed source, fixtures, or docs beyond placeholders. **Rationale:** prevent credential leakage; `.env` usage requires `.gitignore` enforcement (`.env` must be listed). **Exceptions:** none.

**BR-101** — **Default offline CI (`pytest` without `GENERIC_AGENT_REAL_LLM=1`)** does not require LangSmith variables because no live LangChain-traced provider round-trip is asserted. **Rationale:** keep CI green without secrets. **Exceptions:** none.

**BR-102** — **Live integration tests** (`GENERIC_AGENT_REAL_LLM=1` flows that call real chat models) MUST run with tracing **enabled** and with **both** a valid tracing API key **and** a non-empty project name, per **Data & Interfaces**. Disabling tracing for those runs is **not** allowed. **Rationale:** satisfies "all project … store tracing data in LangSmith" for real inference paths. **Exceptions:** none.

**BR-103** — **LangSmith network unavailability must not silently pass tests.** If LangSmith SaaS is unreachable during a live integration test run, the run MUST surface a visible warning or error — it MUST NOT succeed silently as if tracing were active. If the failure is definitively due to a LangSmith SaaS outage (e.g. HTTP 503), the affected test may be marked `xfail` with an explanatory message, but it must not pass green. **Rationale:** a silent pass would violate **FR-103** by hiding the absence of traces. **Exceptions:** none.

## Non-Functional Requirements

**NFR-100 (Must)** — Trace visibility latency  
**Given** a successful live **`invoke`** as in **FR-103**, **when** the operator opens the LangSmith UI for the configured project within **120 seconds**, **then** the new run is **already visible** (no reliance on delays beyond **120 seconds** for normal SaaS availability). **Rationale:** 120 seconds is a conservative upper bound based on LangSmith SaaS ingestion SLAs and empirical observation during library development; it accommodates typical network jitter without requiring polling. **Baseline:** measured once manually or via optional automation against LangSmith SaaS from the contributor's network; failures beyond vendor outages are in scope for investigation.

**NFR-101 (Should)** — Documentation discoverability  
**Given** the README table of contents or top-level "Integration" area, **when** the reader searches for "LangSmith" or "tracing", **then** they reach the tracing subsection within **two clicks** or **one** in-page anchor navigation from README root.

## Data & Interfaces

Environment variables **touched by this spec** (canonical names for this repository; aligned with LangChain/LangSmith Python integrations):

| Variable | Required when | Purpose |
|----------|----------------|---------|
| **`LANGCHAIN_TRACING_V2`** | Live integration tests and any documented "full tracing" local run | Must be exactly **`"true"`** (lowercase) so LangChain emits traces to LangSmith; other representations (`True`, `1`, `yes`) are **not** guaranteed to activate tracing in the pinned stack and MUST NOT be relied upon |
| **`LANGCHAIN_API_KEY`** | Same | Secret credential for LangSmith ingestion ("tracing key") |
| **`LANGCHAIN_PROJECT`** | Same | Logical project name in LangSmith; auto-created on first trace ingestion if it does not yet exist |
| **`LANGCHAIN_ENDPOINT`** | Optional | API base URL; omit for default LangSmith SaaS |
| **`GENERIC_AGENT_REAL_LLM`** | To opt in to live LLM tests | When set to `1`, pytest runs tests marked `real_llm`; MUST NOT be set in default CI; required alongside the four `LANGCHAIN_*` vars for any live test run |

**Note on `LANGSMITH_*` aliases:** Some LangChain stack versions also recognise `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT` as aliases. All code, docs, and tests in this repository MUST use only the four canonical `LANGCHAIN_*` names above; implementations MUST NOT rely on aliases.

**Library version constraints:** The requirements in this spec are validated against the following pinned stack (from `pyproject.toml`):

| Package | Minimum version |
|---------|----------------|
| Python | 3.10 |
| `langgraph` | 0.2 |
| `langchain-core` | 0.3 |
| `langchain-anthropic` | 1.4.3 |
| `langchain-openai` | 1.2.1 |
| `langsmith` | transitive via `langchain-core`; no independent floor pinned |

If the pinned stack changes the set of accepted `LANGCHAIN_TRACING_V2` values or the banned-identifier semantics in **VC-102**, this spec must be updated before merging the dependency bump.

**Relationship to parent spec:** Chat models remain **injected** (**FR-005**); tracing is configured **outside** `create_agent` via environment, which is how LangChain attaches run trees without changing the factory signature.

## Verification Criteria

**VC-100: README/USAGE tracing checklist**  
**Scenario:** Documentation audit before release.  
**Input/State:** Working tree at spec-approved version.  
**Expected Result:** README (and USAGE if present) contains a subsection titled or clearly referring to LangSmith tracing listing **`LANGCHAIN_TRACING_V2`**, **`LANGCHAIN_API_KEY`**, **`LANGCHAIN_PROJECT`**, optional **`LANGCHAIN_ENDPOINT`**, states they belong in **`.env`** for local use, and includes a **placeholder-only** example (no real key material).  
**Failure Mode Covered:** Missing docs (**FR-100**).

**VC-101: Live tests fail closed without tracing**  
**Scenario:** Contributor runs real LLM suite without tracing env.  
**Input/State:** `GENERIC_AGENT_REAL_LLM=1`, provider/model keys set, **`LANGCHAIN_API_KEY`** unset **or** **`LANGCHAIN_TRACING_V2`** not exactly `"true"`.  
**Expected Result:** Pytest exits with a **non-zero exit code**; the affected test items are marked **`ERROR`** (not `skip` or `xfail`); the error or fixture output includes: (a) the name of each missing or non-compliant variable, and (b) the string `"tracing"` or `"LangSmith"` so the cause is unambiguous. The failure MUST occur at **fixture setup** — before any HTTP call to the model provider.  
**Failure Mode Covered:** Silent omission of traces (**FR-101**, **BR-102**).

**VC-102: No tracing suppression in library**  
**Scenario:** Static guardrail on package sources.  
**Input/State:** Tree under **`src/generic_agent/`**.  
**Expected Result:** Automated search finds **zero** occurrences of the following patterns initiated by library code (this table is the definitive banned list encoded in the guardrail test module):

| Banned pattern | Reason |
|---|---|
| `set_tracing_disabled(` | LangSmith client API to disable tracing |
| `tracing_enabled(False)` | LangChain context manager disabling tracing |
| `LANGCHAIN_TRACING_V2` assigned to `"false"` or `""` | Env override disabling tracing |
| `LANGSMITH_TRACING` assigned to `"false"` or `""` | Alias env override disabling tracing |
| `LangSmithClient(` … `hide_outputs=True` | Client option whose sole purpose is to mute export |
| `LangSmithClient(` … `hide_inputs=True` | Same |

Occurrences inside comments that **quote external documentation verbatim** are permitted; all other occurrences fail the check.  
**Failure Mode Covered:** Library accidentally turns tracing off (**FR-102**).

**VC-103: LangSmith UI shows run after minimal live invoke**  
**Scenario:** Manual acceptance for tracing end-to-end.  
**Input/State:** All mandatory tracing vars set; LangSmith project **`P`** empty or identifiable time window; single **`invoke`** of **`create_agent`** minimal graph with live OpenAI (`gpt-4o-mini` or current default) or Anthropic (`claude-haiku-4-5` or current default) model per repo conventions; clock noted.  
**Expected Result:** Within **120 seconds**, LangSmith project **`P`** shows a new run whose timing overlaps the **`invoke`** window and includes LLM/graph-related spans consistent with one successful completion (**FR-103**, **NFR-100**).  
**Failure Mode Covered:** Traces never arrive despite "success" completion.

**VC-104: LangSmith UI shows run after ReAct live invoke**  
**Scenario:** Manual acceptance for multi-step graph.  
**Input/State:** Same as **VC-103**, but **`agent_mode`** **`react`** with at least one tool round-trip (parent **FR-007** scenario).  
**Expected Result:** Within **120 seconds**, LangSmith shows a run reflecting **multiple** steps (tool + model), not only a single flat LLM call.  
**Failure Mode Covered:** Partial tracing for complex graphs (**FR-103**).

**VC-105: Examples reference canonical tracing variables**  
**Scenario:** Documentation audit of example scripts.  
**Input/State:** Every file under `examples/` documented as runnable with a live key.  
**Expected Result:** Each such file's docstring or adjacent USAGE section contains all four canonical variable names (`LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`, `LANGCHAIN_ENDPOINT`) and states they should be loaded from `.env` alongside the provider API key. An automated grep of `examples/` for these four strings must return at least one match per canonical variable.  
**Failure Mode Covered:** Example contributors omit tracing setup (**FR-104**).

**VC-106: LangSmith tracing section reachable within two navigations**  
**Scenario:** Documentation discoverability audit.  
**Input/State:** README at repository root.  
**Expected Result:** The string `"LangSmith"` or `"tracing"` appears in the README table of contents or a top-level section heading with an anchor link that navigates directly to the tracing subsection. A human reviewer can reach the tracing content from the README root in **one click** (anchor) or at most **two clicks** (ToC → subsection page).  
**Failure Mode Covered:** Tracing documentation buried or undiscoverable (**NFR-101**).

## Open Questions

_None — all decisions folded above._

## Assumptions

- Contributors validating **VC-103** / **VC-104** have access to a LangSmith workspace where **`LANGCHAIN_API_KEY`** is authorized for project creation/ingestion.
- LangSmith SaaS **standard** endpoint is reachable from environments where real LLM tests run unless **`LANGCHAIN_ENDPOINT`** explicitly points elsewhere.
- `LANGCHAIN_PROJECT` that does not yet exist in the LangSmith workspace is auto-created on first trace ingestion; contributors do not need to pre-create projects manually.
