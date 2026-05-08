# generic_agent

LangGraph-based factory that returns a compiled LangChain **Runnable** for **minimal**, **ReAct**, and optional **reflection** modes.

## Integration guide

The **full** integration reference—**factory parameters** (all `AgentConfig` fields, `agent_mode` / `tools` rules), **message schema** and **`SystemMessage` at index 0** (FR-009), **tool contract**, **XML vs Markdown** (`template_mode`), **completion status** matrix (`success` / `max_iterations` / `error`), **real-LLM** test instructions, and the **NFR-007** concurrency note (callers must **serialize** concurrent use of the same Runnable instance or use **separate** compiled graphs)—lives in **`README.md`** at the repository root. Clone or browse the repo and open that file alongside this site.

## Build these docs

From the repository root, with dev dependencies installed (`uv sync --all-groups`):

```bash
uv run mkdocs build --strict
```

Artifacts are emitted under `site/`.
