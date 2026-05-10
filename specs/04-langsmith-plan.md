# Implementation Plan: LangSmith tracing (observability)

| Field | Value |
|-------|-------|
| Spec | [specs/04-langsmith.md](./04-langsmith.md) |
| Version | 0.1 |
| Created | 2026-05-10 |

## Overview

Four iterations implement all automated requirements from the spec. Manual
acceptance (VC-103, VC-104) is out of scope for automated delivery but is
called out in each iteration that enables it.

---

## Iteration 1: Static guardrail — no tracing suppression in library

**Goal:** Automated test (runs in offline suite) that scans `src/generic_agent/`
for the six banned patterns defined in VC-102 and fails if any are found.

### Scope

- Create `tests/test_no_tracing_suppression.py` with a single parametrized test
  that searches every `.py` file under `src/generic_agent/` for the banned
  patterns from VC-102, excluding comment-only occurrences.

### Out of scope

- Fixture changes, documentation, example updates.

### Documentation updates

- None required for this iteration.

### Success criteria

1. `uv run pytest tests/test_no_tracing_suppression.py -v` exits 0 and all
   parametrized cases PASS.
2. Manually inserting `set_tracing_disabled(` into any `.py` under
   `src/generic_agent/` causes the test to FAIL (smoke-check, then revert).

### Commit message

```
test(guardrail): add static check for tracing-suppression patterns (VC-102)
```

---

## Iteration 2: Live-test tracing precondition fixture

**Goal:** Autouse session fixture in `tests/integration_real/conftest.py` that
checks for valid tracing configuration before any model HTTP call and raises a
pytest ERROR (not skip) if anything is missing or non-compliant.

### Scope

- Add `require_tracing` session-scoped autouse fixture to
  `tests/integration_real/conftest.py`.
- Checked conditions (all must hold):
  - `LANGCHAIN_TRACING_V2` is exactly `"true"` (lowercase string).
  - `LANGCHAIN_API_KEY` is set and non-empty.
  - `LANGCHAIN_PROJECT` is set and non-empty.
- On failure: `pytest.fail(...)` (produces ERROR, not skip/xfail) with a
  message that names each non-compliant variable and contains the word
  `"LangSmith"`.
- Fixture must be evaluated before `real_chat_model_factory` builds a model,
  i.e. it must be session-scoped and declared before any model fixture in the
  file.

### Out of scope

- Invalid credential (HTTP 401) detection — that would require a network call
  at fixture time; spec FR-101 allows this to surface within one
  trace-submission attempt, not necessarily at fixture setup.
- Changes to the top-level `conftest.py` or unit tests.

### Documentation updates

- None required for this iteration (documentation is Iteration 3).

### Success criteria

1. `GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/ -v
   --collect-only` with tracing vars unset: pytest prints `ERROR` for fixture
   setup and exits non-zero.
2. Error message contains `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`,
   `LANGCHAIN_PROJECT`, and the word `"LangSmith"`.
3. Offline suite (`uv run pytest tests/ -v`) is unaffected (integration_real
   is still skipped without `GENERIC_AGENT_REAL_LLM=1`).

### Commit message

```
test(integration): require LangSmith tracing vars before live LLM runs (FR-101, BR-102)
```

---

## Iteration 3: Documentation — LangSmith tracing section

**Goal:** README and USAGE contain a discoverable LangSmith tracing section
listing all four canonical env vars with a placeholder `.env` example.

### Scope

- Add a `## LangSmith tracing` section to `README.md` immediately after the
  "Running real-LLM tests" subsection, containing:
  - One-paragraph explanation of why tracing must be enabled for live runs.
  - Table of the four canonical vars (`LANGCHAIN_TRACING_V2`,
    `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`, `LANGCHAIN_ENDPOINT`) with
    semantics.
  - `.env` example block with placeholder-only values (no real keys).
  - Note that tracing vars must be set alongside provider keys.
- Add the word `"LangSmith"` to the "Running real-LLM tests" header or as an
  anchor alias so it is reachable from the README top within one in-page
  navigation.
- Add a short bullet in the `## Integration documentation checklist` at the
  bottom of `README.md`.
- Add a one-paragraph "LangSmith tracing" note in `USAGE.md` after the
  existing preamble, pointing to the README section.

### Out of scope

- MkDocs site changes.
- Example script changes (Iteration 4).

### Documentation updates

- `README.md` — LangSmith section and checklist bullet.
- `USAGE.md` — brief tracing preamble note.

### Success criteria

1. `grep -c "LANGCHAIN_TRACING_V2" README.md` ≥ 1.
2. `grep -c "LANGCHAIN_API_KEY" README.md` ≥ 1.
3. `grep -c "LANGCHAIN_PROJECT" README.md` ≥ 1.
4. `grep -c "LANGCHAIN_ENDPOINT" README.md` ≥ 1.
5. `grep -c "LangSmith" README.md` ≥ 1 (discoverability).
6. README contains a fenced code block with `.env` content (grep for
   `LANGCHAIN_TRACING_V2=true`).
7. `grep -c "LangSmith" USAGE.md` ≥ 1.
8. Full offline suite still green: `uv run pytest` exits 0.

### Commit message

```
docs: add LangSmith tracing section to README and USAGE (FR-100, NFR-101)
```

---

## Iteration 4: Examples — canonical tracing variable references

**Goal:** Each example file documented as runnable with a live key references
all four canonical tracing vars and the `.env` pattern in its module docstring
or an adjacent note.

### Scope

- Update module-level docstring (or add a `# --- LangSmith tracing ---`
  comment block) in each of these three example files:
  - `examples/simple_summarization.py`
  - `examples/conversation_memory.py`
  - `examples/meal_suggestion.py`
- Each file must mention all four canonical names:
  `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`,
  `LANGCHAIN_ENDPOINT`.
- Phrasing: "Load these from the same `.env` as your provider API key."
- `examples/test_examples.py` is not a runnable integration script; skip it.

### Out of scope

- Functional changes to example logic.
- Automated VC-105 grep test (VC-105 is a doc-audit step, not a pytest test;
  the success criteria below cover it directly).

### Documentation updates

- Module docstrings in the three example files.

### Success criteria

1. For each of the four canonical var names:
   `grep -r "LANGCHAIN_TRACING_V2" examples/` ≥ 1 match,
   `grep -r "LANGCHAIN_API_KEY" examples/` ≥ 1 match,
   `grep -r "LANGCHAIN_PROJECT" examples/` ≥ 1 match,
   `grep -r "LANGCHAIN_ENDPOINT" examples/` ≥ 1 match.
2. `grep -r "\.env" examples/simple_summarization.py examples/conversation_memory.py examples/meal_suggestion.py`
   returns at least one match per file.
3. Full offline suite green: `uv run pytest` exits 0.

### Commit message

```
docs(examples): reference canonical LangSmith tracing vars in example docstrings (FR-104, VC-105)
```
