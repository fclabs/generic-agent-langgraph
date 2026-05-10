# Implementation Plan: Examples, usage documentation, and runnable samples

**Spec**: [specs/03-examples-and-usage.md](./03-examples-and-usage.md)

This plan delivers `USAGE.md` (three copy-paste scenarios), an `examples/` package with runnable modules for each scenario, and stub-based pytest tests that cover all verification criteria without network access. It also wires `examples/` into the default `pytest` collection path via `pyproject.toml`.

**Current state** (relevant to plan execution): `examples/` modules and `USAGE.md` exist as untracked files with most logic in place. `pyproject.toml` already lists `examples` in `testpaths`. Two gaps remain open — VC-210 (no failure-path test) and VC-204 (datetime tool is not mocked to a fixed hour) — and must be closed before the final commit.

---

## Iteration 1: Project scaffold and pytest discovery

**Goal**: Guarantee that `pytest` discovers the `examples/` directory and that the package is importable, so every subsequent iteration can run tests immediately.

**Scope**:
- Ensure `pyproject.toml` `[tool.pytest.ini_options] testpaths` includes `"examples"` (add if missing)
- Ensure `examples/__init__.py` exists (create empty file if missing)
- Verify `uv run pytest --collect-only -q` exits 0 and lists a path under `examples/`

**Out of scope**:
- Any example modules, tests, or USAGE.md content

**Success criteria**:
- **VC-206**: `uv run pytest --collect-only -q` exits 0 and output includes at least one line referencing `examples/`
- `uv run pytest tests/ -q` — all pre-existing tests pass (no regressions)

**Documentation updates**:
- None

**Commit message**:
```
chore: wire examples/ into pytest testpaths and package scaffold
```

---

## Iteration 2: Summarization example and tests

**Goal**: Deliver `examples/simple_summarization.py` with a `build_summarization_agent` factory and two stub-based tests — one success path and one failure path.

**Scope**:
- `examples/simple_summarization.py`:
  - `build_summarization_agent(model) -> Runnable` calls `create_agent(AgentConfig(agent_mode="auto", tools=(), ...))`
  - `if __name__ == "__main__"` block that raises `SystemExit` with a usage message (no hardcoded keys)
- `examples/test_examples.py` (or `examples/tests/test_summarization.py`): stub tests
  - **Success test** (VC-202): stub `invoke` returns `AIMessage(content="• One\n• Two")` → `result["output"].completion_status == "success"` and `result["output"].text` non-empty
  - **Failure test** (VC-210): stub `invoke` raises `Exception("model error")` → `invoke` propagates the exception **or** returns state with `completion_status != "success"`; the agent must not silently succeed
- `USAGE.md` section 1: heading "Simple summarization agent", states `agent_mode="minimal"` or `"auto"` with empty tools, references `create_agent`, shows `messages` input shape

**Out of scope**:
- Conversation and meal scenarios

**Success criteria**:
- **VC-202**: `uv run pytest -q -k test_summarization` (or equivalent) → success-path test passes; `completion_status == "success"` and non-empty text
- **VC-210**: failure-path test passes — exception surfaced or `completion_status != "success"`
- **VC-209**: `grep -r "OPENAI_API_KEY\|ANTHROPIC_API_KEY" examples/` → no output
- Pre-existing tests still pass

**Documentation updates**:
- `USAGE.md`: add "1. Simple summarization agent" section with `agent_mode`, `create_agent`, and `messages` references

**Commit message**:
```
feat(examples): add summarization example with success and failure-path tests
```

---

## Iteration 3: Conversation memory example and tests

**Goal**: Deliver `examples/conversation_memory.py` demonstrating caller-maintained short-term memory, verified by a test that confirms prior turns are present in the second invocation's `messages`.

**Scope**:
- `examples/conversation_memory.py`:
  - `build_conversation_agent(model) -> Runnable` calls `create_agent(AgentConfig(agent_mode="auto", tools=(), ...))`
  - `ConversationSession` class: holds `messages: list[HumanMessage | AIMessage]`; `say(user_text)` appends `HumanMessage`, invokes agent, appends `AIMessage(content=result["output"].text)`, returns reply text
  - No library-managed buffer — session owns the list (BR-201)
  - `if __name__ == "__main__"` guard with no keys
- Tests:
  - **Thread-growth test** (VC-203): after two `session.say(...)` calls, capture what `messages` the stub received on the second call; assert it contains the first `HumanMessage` and the first `AIMessage` (from turn one) in order, after the system message at index 0
- `USAGE.md` section 2: heading "Conversation agent with short-term memory", states `agent_mode="auto"` with empty tools, explains caller-maintained `messages` (BR-201), references `create_agent` and `messages` input

**Out of scope**:
- Library-managed persistence, checkpointing, or summarization (BR-201 out-of-scope)
- Meal scenario

**Success criteria**:
- **VC-203**: `uv run pytest -q -k test_conversation` → thread-growth test passes; second-turn `messages` include prior `HumanMessage` and `AIMessage` content in order, after system message at index 0
- **VC-209**: still no API keys in `examples/`
- All prior iteration tests still pass

**Documentation updates**:
- `USAGE.md`: add "2. Conversation agent with short-term memory" section explaining caller-managed thread pattern and no-library-buffer constraint

**Commit message**:
```
feat(examples): add conversation memory example and thread-growth test
```

---

## Iteration 4: Meal example, inspect helper, and complete USAGE.md

**Goal**: Deliver the ReAct meal example with a mocked-clock datetime tool, a `Recipe` dataclass, an `inspect`-based milk-check helper, and a USAGE.md meal section with clearly separated sub-sections for LLM reflection and Python inspect validation.

**Scope**:
- `examples/meal_suggestion.py`:
  - `MILK_KEYWORDS: tuple[str, ...]` — documented keyword list (e.g., `"milk"`, `"cream"`, `"butter"`, `"cheese"`, `"yogurt"`, `"whey"`, `"ghee"`)
  - `Recipe` dataclass: `name: str`, `ingredients: tuple[str, ...]` (or `list[str]`) — `ingredients` is required
  - `recipe_has_no_milk_via_inspect(recipe) -> bool` — uses `inspect.getmembers` to retrieve field values, guards with `dataclasses.is_dataclass`, returns `True` when no ingredient substring matches any `MILK_KEYWORDS` entry (BR-203, FR-205)
  - `get_local_hour` — `@tool` returning current hour from `datetime`
  - `build_meal_agent(model, *, enable_reflection: bool = False) -> Runnable` — calls `create_agent` with `agent_mode="react"`, `tools=(get_local_hour,)`, and optionally `reflection_instructions`
  - `if __name__ == "__main__"` guard with no keys
- Tests:
  - **Meal tool test** (VC-204): patch `datetime.datetime.now` (or `datetime.now`) to return a fixed time where `hour = 12`; stub model forces one tool call then terminal message; assert tool ran at least once and `completion_status == "success"`
  - **Milk-check positive** (VC-205): `Recipe(name="Salad", ingredients=("lettuce", "tomato"))` → `recipe_has_no_milk_via_inspect` returns `True`
  - **Milk-check negative** (VC-205): `Recipe(name="Toast", ingredients=("bread", "whole milk"))` → returns `False`
- `USAGE.md` section 3: heading "Meal suggestion with a datetime tool + reflection vs `inspect`"
  - Sub-section **"LLM reflection (`reflection_instructions`)"**: describes `AgentConfig.reflection_instructions`, references FR-010 and BR-006, states it is advisory only (BR-202)
  - Sub-section **"Python `inspect` validation (`recipe_has_no_milk_via_inspect`)"**: describes `Recipe` dataclass, `MILK_KEYWORDS`, and `inspect.getmembers` usage; references BR-203
  - These must appear as distinct labeled blocks, not merged into one paragraph (VC-207)

**Out of scope**:
- Exhaustive allergen coverage beyond `MILK_KEYWORDS` (A-202)
- Any new library features or agent modes

**Success criteria**:
- **VC-201**: `USAGE.md` contains three clearly labeled section headings matching summarization, conversation memory, and meal+datetime+reflection/inspect
- **VC-204**: `uv run pytest -q -k test_meal_agent_invokes_datetime_tool` → tool ran at least once; `completion_status == "success"`; datetime patched to noon (deterministic)
- **VC-205**: `uv run pytest -q -k test_recipe_has_no_milk_via_inspect` → positive case returns `True`, negative case returns `False`
- **VC-207**: `USAGE.md` meal section has two labeled sub-sections — one for LLM reflection, one for Python inspect — as distinct blocks
- **VC-208**: `uv run pytest examples/ --tb=no -q` → wall time ≤ 5 seconds (verify from pytest output)
- **VC-209**: `grep -r "OPENAI_API_KEY\|ANTHROPIC_API_KEY" examples/` → no output
- **Full suite**: `uv run pytest tests/ examples/ -q` → all tests pass

**Documentation updates**:
- `USAGE.md`: complete all three scenario sections; add the two labeled sub-sections under scenario 3

**Commit message**:
```
feat(examples): add meal/inspect example, fix datetime mock, complete USAGE.md
```

---

## Final Verification

Cross-check each requirement from the original spec:

| Requirement | VC(s)      | Iteration(s) | Verification |
|-------------|------------|--------------|--------------|
| FR-201      | VC-201     | Iter 4       | `USAGE.md` has three labeled scenario headings |
| FR-202      | VC-202     | Iter 2       | `uv run pytest -q -k test_summarization_minimal_success` passes |
| FR-203      | VC-203     | Iter 3       | `uv run pytest -q -k test_conversation` passes; second-turn messages include prior turn |
| FR-204      | VC-204     | Iter 4       | `uv run pytest -q -k test_meal_agent_invokes_datetime_tool` passes; tool ran ≥ 1 |
| FR-205      | VC-207     | Iter 4       | `USAGE.md` section 3 has two labeled sub-sections (LLM reflection / inspect) |
| FR-206      | VC-206     | Iter 1       | `uv run pytest --collect-only -q` lists `examples/` path |
| BR-201      | VC-203     | Iter 3       | `ConversationSession` holds list; no library buffer; confirmed by test |
| BR-202      | —          | Iter 4       | `USAGE.md` states reflection is advisory only; no VC (negative guarantee) |
| BR-203      | VC-205     | Iter 4       | `recipe_has_no_milk_via_inspect` uses `inspect.getmembers` on `Recipe` instance |
| NFR-201     | VC-208     | Iter 4       | `uv run pytest examples/ --tb=no -q` wall time ≤ 5 s |
| NFR-202     | VC-209     | Iters 2–4    | `grep -r "OPENAI_API_KEY\|ANTHROPIC_API_KEY" examples/` → no output |

**Final acceptance test**:

```bash
# 1. Full test suite (pre-existing + examples)
uv run pytest tests/ examples/ -q

# 2. Examples are discovered by default pytest
uv run pytest --collect-only -q 2>&1 | grep "examples/"

# 3. No secrets in examples directory
grep -r "OPENAI_API_KEY\|ANTHROPIC_API_KEY" examples/ && echo "FAIL: secrets found" || echo "PASS"

# 4. USAGE.md has three scenario headings
python - <<'EOF'
import re, pathlib, sys
content = pathlib.Path("USAGE.md").read_text()
headings = re.findall(r"^## .+", content, re.MULTILINE)
assert len(headings) >= 3, f"Expected ≥3 top-level headings, got {len(headings)}: {headings}"
print(f"PASS: {len(headings)} scenario headings found")
EOF

# 5. USAGE.md meal section has two distinct labeled sub-sections
python - <<'EOF'
import pathlib, sys
content = pathlib.Path("USAGE.md").read_text()
assert "reflection_instructions" in content, "Missing reflection_instructions mention"
assert "inspect" in content.lower(), "Missing inspect mention"
# Both must appear as sub-section headings or labeled paragraphs — not in the same paragraph
llm_pos = content.lower().find("llm reflection")
inspect_pos = content.lower().find("inspect")
assert llm_pos != -1 and inspect_pos != -1, "Both labels must appear"
assert abs(llm_pos - inspect_pos) > 20, "Labels appear too close — likely merged"
print("PASS: LLM reflection and inspect are distinct blocks")
EOF

# 6. Examples test timing
uv run pytest examples/ --tb=no -q  # observe: should complete in ≤ 5 s
```
