# Usage guide: integration patterns

This guide complements [README.md](README.md) with **small, composable patterns** you can copy into a service. All snippets assume Python 3.10+, an injected LangChain-compatible chat model, and:

```python
from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent
```

Runnable input is always a state dict with a **`messages`** list of LangChain **`BaseMessage`** objects; the graph merges the assembled system prompt at **index 0** per **FR-009** (see README).

**LangSmith tracing:** example scenarios (`examples/test_examples.py` agent tests and `python -m examples.*` entry points) always call a **live** chat model when you opt in with `GENERIC_AGENT_REAL_LLM=1`. Set `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`, and optionally `LANGCHAIN_ENDPOINT` in your `.env` alongside the provider API key. Tracing is mandatory for those live runs — see [README.md — LangSmith tracing](README.md#langsmith-tracing) for the full variable table and a `.env` example.

---

## 1. Simple summarization agent

**Use when:** one user message → one assistant reply, **no tools**.

**Mode:** `agent_mode="minimal"` or **`"auto"`** with **empty** effective `tools` (resolves to minimal under **FR-103**).

**Steps:**

1. Build `AgentConfig` with a summarization-focused `instructions_task` and **no tools** (`tools=()`).
2. Call `create_agent(config, model)` — **FR-011** is the sole public factory.
3. `invoke({"messages": [HumanMessage(content=user_text)]})` — `messages` is the state-dict input shape (**FR-009**).
4. Read `result["output"].text` and `result["output"].completion_status`.

**Runnable reference implementation:** [examples/simple_summarization.py](examples/simple_summarization.py)

---

## 2. Conversation agent with short-term memory

**Use when:** multiple turns where the model should see prior user and assistant messages.

**Mode:** `agent_mode="auto"` with **empty** `tools` (resolves to minimal under **FR-103**); a conversation agent does not need tools to recall prior turns.

**Important — caller-managed memory (BR-201):** `generic_agent` does **not** ship a built-in memory store, checkpointer, or summarizer. **Short-term memory** means **you** append turns to `messages` before each `invoke` (the **FR-009** input contract). There is no hidden buffer inside the library.

**Steps:**

1. Keep a list `messages: list[BaseMessage]` in your session object (in-memory, Redis, database — whatever you choose). The library will not persist it for you.
2. On each user turn, append `HumanMessage(content=...)` to **your** list.
3. `invoke({"messages": messages})` — the graph merges the assembled system prompt at index 0 (**FR-009**); your prior `HumanMessage` / `AIMessage` turns are passed through unchanged.
4. On success, append `AIMessage(content=result["output"].text)` to your list before the next turn.

**Runnable reference implementation:** [examples/conversation_memory.py](examples/conversation_memory.py)

---

## 3. Meal suggestion with a datetime tool + reflection vs `inspect`

**Use when:** the model should **call a tool** to read the clock and then propose a meal — with two clearly separated validation layers.

**Mode:** **`agent_mode="react"`** (or **`"auto"`** with **non-empty** tools, resolved per **FR-103**).

**Steps:**

1. Define a `@tool` that reads time from `datetime` / `zoneinfo` (see [examples/meal_suggestion.py](examples/meal_suggestion.py) — `get_local_hour`).
2. Pass that tool through `AgentConfig.tools`; `create_agent` (**FR-011**) compiles a tool-calling ReAct graph (**FR-015**).
3. Optionally enable an extra LLM critique pass via `AgentConfig.reflection_instructions` (see 3a below).
4. Use `recipe_has_no_milk_via_inspect` to apply a deterministic ingredient gate **outside** the LLM (see 3b below).

**Runnable reference implementation:** [examples/meal_suggestion.py](examples/meal_suggestion.py)

> **Reflection vs `inspect` — please keep these distinct.** Sections **3a** and **3b** describe two completely different mechanisms; do not conflate them (**VC-207**).

### 3a. LLM reflection (`reflection_instructions`)

`AgentConfig.reflection_instructions` configures an **optional extra LLM call** that runs after a **successful** primary phase (**FR-010**, **BR-006**). It receives the assistant's last message and produces a critique. The example registers a reflection prompt that asks the model to reject responses containing common dairy keywords and to propose an alternative when needed.

**This is advisory only.** A model-generated critique is **not** a dietary safety certification (**BR-202**). It is the same kind of probabilistic output as the primary phase and can miss ingredients, hallucinate substitutions, or mis-label inputs. Treat reflection output as a soft signal, not a guarantee.

### 3b. Python `inspect` validation (`recipe_has_no_milk_via_inspect`)

The example also ships a **deterministic, code-side** check that operates on a structured Python object — a `Recipe` dataclass — **not** on free-form LLM output (**BR-203**):

```python
@dataclass(frozen=True)
class Recipe:
    name: str
    ingredients: tuple[str, ...]
```

`recipe_has_no_milk_via_inspect(recipe)`:

- guards with `dataclasses.is_dataclass` (optional),
- walks fields via `inspect.getmembers(recipe)` (illustrating Python's `inspect` API rather than direct attribute access),
- and returns `True` only when no ingredient string contains a substring from the documented `MILK_KEYWORDS` tuple (`"milk"`, `"cream"`, `"butter"`, `"cheese"`, `"yogurt"`, `"whey"`, `"ghee"` — illustrative only per assumption **A-202**).

This is **not** legal or medical advice and the keyword list is not exhaustive, but it is **deterministic** and unit-testable.

---

## Running the examples' tests

- **Deterministic checks** (`recipe_has_no_milk_via_inspect`) run offline on every `pytest examples/` invocation.
- **Summarization, conversation, and meal agents** are covered by `@pytest.mark.real_llm` tests and call your configured provider (same env vars as `tests/integration_real/`). Without opt-in they are **skipped**; with credentials:

```bash
export GENERIC_AGENT_REAL_LLM=1
uv run pytest examples/
```

Run a single module from the repo root (loads env from your shell or `.env` tooling):

```bash
GENERIC_AGENT_REAL_LLM=1 uv run python -m examples.simple_summarization
```

Default `uv run pytest` from the repo root also collects **`examples/`** when `testpaths` includes it (see `pyproject.toml`).
