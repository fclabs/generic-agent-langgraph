# Implementation Plan: Unified agent generation and configuration resolution

**Spec reference:** [specs/02-unify-agent-generation.md](./02-unify-agent-generation.md)

**Summary:** Extend `AgentConfig` and `create_agent` so `agent_mode="auto"` resolves to `minimal` or `react` from the effective tools list after the optional tools override, then validate and dispatch as today. Migrate behavioral tests to the unified factory and document explicit vs auto mode in README and docstrings.

**Spec review (prerequisite):** Reviewed against the ten review dimensions. **Verdict: READY** for planning. **Should-fix (non-blocking):** Align **BR-101** with the **Resolution note** (remove the stale pointer to Open Questions for “exact field representation”; `agent_mode="auto"` is already specified there).

---

## Iteration 1: Auto resolution in config and factory

**Goal:** Implement merge → resolve → validate → dispatch so automatic mode is deterministic and backward compatible for explicit `minimal` / `react`.

**Scope:**

- Extend `AgentMode` to include `"auto"`; document input-only vs resolved concrete modes in `AgentConfig` docstrings ([spec Data & interfaces](./02-unify-agent-generation.md#data--interfaces)).
- Implement `_resolve_auto_mode` (or equivalent) in the factory module: after tools override merge, replace `"auto"` with `"minimal"` if `len(tools) == 0` else `"react"`.
- Call resolution **before** `validate()` so **BR-102** holds ([spec](./02-unify-agent-generation.md#business-rules)).
- In `AgentConfig.validate()`, reject `agent_mode == "auto"` with `ValueError` naming `agent_mode` (direct `validate()` without factory remains invalid).
- Update `create_agent` docstring: auto semantics, merge order, validation pairing (**FR-102**, **FR-103**, **FR-104**, **FR-105**).

**Out of scope** (deferred):

- README table updates (Iteration 3).
- Test file migrations outside factory-focused tests (Iteration 2).

**Success criteria:**

- **VC-101 / VC-102:** New or extended factory tests: `auto` + empty tools → runnable with minimal-compatible stub; `auto` + non-empty tools (valid LangChain tool callables) → runnable with ReAct-compatible stub.
- **VC-105:** `auto`, empty tools, `max_react_iterations` set → `ValueError` matching `max_react_iterations`.
- **VC-106 / VC-107:** Override clears tools under `auto` → minimal success; override adds tools under `auto` → react success.
- **VC-103 / VC-104 / VC-023 / VC-027 / VC-029 / VC-030:** Existing explicit-mode validation tests still pass unchanged in intent.
- **NFR-102:** Full unit suite still passes with no changes to explicit-mode call sites.
- Commands: `pytest tests/unit/test_factory_validation.py tests/unit/test_minimal_graph.py tests/unit/test_react_graph.py tests/unit/test_reflection.py -q` → all pass.

**Documentation updates:**

- `src/generic_agent/config.py` — `AgentConfig` / `AgentMode` field semantics for `"auto"` and `validate()` behavior.
- `src/generic_agent/factory.py` — parameter and validation bullets for auto and merge order.

**Commit message** (draft):

`feat(factory): resolve agent_mode auto from effective tools after merge`

---

## Iteration 2: Unified factory in tests and NFR-020 compliance

**Goal:** Ensure every behavioral test obtains compiled graphs via `create_agent` and prove grep compliance for **NFR-020** / **VC-109**.

**Scope:**

- Replace direct `build_minimal_graph` / `build_react_graph` usage in `tests/` with `create_agent`, preserving stubs, spies, and assertions (spies may need to remain compatible with factory-wrapped models).
- Add `test_validate_rejects_auto_before_resolution` (or equivalent) if not already present: `AgentConfig(..., agent_mode="auto").validate()` raises `ValueError` matching `agent_mode`.
- At least one `tests/integration_real` scenario uses `agent_mode="auto"` with empty tools to exercise the real path (**VC-110** intent); others may stay explicit.
- **VC-108 / FR-106:** No new public API required if behavior parity tests for auto vs explicit minimal/react already prove resolved dispatch; if maintainers want a stronger signal, add a short comment in tests referencing indirect satisfaction of **VC-108**.

**Out of scope:**

- Benchmarks under `benchmarks/` (spec **Assumptions** allow direct `build_minimal_graph`).
- Approved-exception module docstrings — only add if a test **must** keep a low-level import; default is zero exceptions.

**Success criteria:**

- **VC-109:** `rg 'build_minimal_graph|build_react_graph' tests/` returns no matches (or only lines in module docstrings explicitly listing an approved exception — target is zero).
- **NFR-020:** All new/updated behavioral tests use `create_agent`.
- **VC-110:** Integration package still documents prerequisites; with `GENERIC_AGENT_REAL_LLM=1` and credentials, integration scenarios pass.
- Commands: `pytest tests/unit -q` → all pass; `rg 'build_minimal_graph|build_react_graph' tests/` → empty (or documented exceptions only).

**Documentation updates:**

- Any test module whose purpose changed (e.g. “graphs” tests now factory-oriented) — one-line module docstring if it clarifies intent.

**Commit message** (draft):

`test: route agent Runnable tests through create_agent; cover auto in integration`

---

## Iteration 3: User-facing docs and spec hygiene

**Goal:** Surface auto mode to integrators and close documentation gaps between spec and repo.

**Scope:**

- **README.md** — Factory parameters table: `agent_mode` values including `"auto"`, merge order of `tools=` before resolution, note that `AgentConfig.validate()` on `"auto"` is unsupported outside `create_agent`.
- **specs/02-unify-agent-generation.md** — Set **Status** toward Implemented (or add Changelog line); fix **BR-101** to reference `agent_mode="auto"` per Resolution note (remove obsolete Open Questions pointer).
- Confirm **NFR-101** unchanged (no new I/O in factory): one sentence in PR or commit body is enough; no code unless profiling shows regression.

**Out of scope:**

- `__init__.py` public re-export of `create_agent` (spec Open Question; defer unless product asks).

**Success criteria:**

- README matches implemented behavior (auto, override order, validation).
- Spec **BR-101** consistent with **Resolution note**.
- Commands: `pytest tests/unit tests/integration_real -q` (expect skips without real LLM env) — no failures.

**Documentation updates:**

- `README.md` — sections covering `AgentConfig` / `create_agent` parameters.
- `specs/02-unify-agent-generation.md` — status + BR-101 wording.

**Commit message** (draft):

`docs: document agent_mode auto and align spec BR-101`

---

## Final Verification

Cross-check each requirement from [specs/02-unify-agent-generation.md](./02-unify-agent-generation.md):

| Requirement | VC(s) | Iteration(s) | Verification |
|-------------|-------|--------------|--------------|
| FR-101 | VC-101, VC-102, existing invoke/ainvoke tests | 1, 2 | Factory returns Runnable with `.invoke` / `.ainvoke`; integration smoke |
| FR-102 | VC-106, VC-107 | 1 | Override merge tests |
| FR-103 | VC-101, VC-102 | 1 | Auto → minimal / react by tool count |
| FR-104 | VC-103, VC-104, existing VC-023/027 | 1 | Explicit mode errors unchanged |
| FR-105 | VC-105 | 1 | Auto minimal + max iterations rejected |
| FR-106 | VC-108 | 2 | Behavior parity (or documented indirect test note) |
| FR-107 | VC-101–104, ReAct/minimal suites | 1, 2 | Full graph behavior tests pass |
| BR-101–BR-103 | VC-101–107 | 1 | Resolution + validate ordering tests |
| NFR-101 | — | 3 | Manual/code review: no new network/model calls in factory |
| NFR-102 | Full regression | 1, 2 | Explicit-mode tests unchanged |
| NFR-020 | VC-109 | 2 | `rg` clean under `tests/` |

**Final acceptance test:**

```bash
cd /path/to/generic-agent
pytest tests/unit -q
rg 'build_minimal_graph|build_react_graph' tests/   # expect: no hits
# Optional, with credentials:
GENERIC_AGENT_REAL_LLM=1 pytest tests/integration_real -q
```

All commands exit 0 (integration may skip without env; no failures).
