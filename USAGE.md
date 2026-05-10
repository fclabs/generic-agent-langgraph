# Usage guide: integration patterns

This guide complements [README.md](README.md) with **small, composable patterns** you can copy into a service. All snippets assume Python 3.10+, an injected LangChain-compatible chat model, and:

```python
from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent
```

Runnable input is always a state dict with a **`messages`** list of LangChain **`BaseMessage`** objects; the graph merges the assembled system prompt at **index 0** per **FR-009** (see README).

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

## Running the examples' tests

Offline tests (no API keys) live next to the examples:

```bash
uv run pytest examples/
```

Default `uv run pytest` from the repo root also collects **`examples/`** when `testpaths` includes it (see `pyproject.toml`).
