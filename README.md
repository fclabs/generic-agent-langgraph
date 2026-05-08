# generic_agent

`generic_agent` is a Python library that will expose a LangGraph-based factory returning a compiled LangChain `Runnable` graph for minimal, ReAct tool-loop, and optional reflection agent modes. This repository is under active development; the public API is introduced in later milestones.

## Install

From the repository root, using [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

To include development tools (pytest, ruff):

```bash
uv sync --all-groups
```

## Tests

Run the offline test suite (real-LLM tests are opt-in and excluded by default):

```bash
uv run pytest
```

To run tests marked `real_llm`, set `GENERIC_AGENT_REAL_LLM` and override default marker selection, for example:

```bash
GENERIC_AGENT_REAL_LLM=1 uv run pytest -m real_llm -o addopts=
```
