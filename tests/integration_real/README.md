# Real LLM Integration Tests

These tests exercise the public `create_agent` graph against a live LangChain chat
model. They are ignored during default offline collection unless
`GENERIC_AGENT_REAL_LLM=1` is set.

## Prerequisites

Install dev dependencies (includes LangChain provider adapters):

```bash
uv sync --all-groups
```

Set the required environment:

```bash
export GENERIC_AGENT_REAL_LLM=1
export GENERIC_AGENT_PROVIDER=openai        # openai or anthropic
export GENERIC_AGENT_MODEL=gpt-4o-mini      # or another chat model
export OPENAI_API_KEY=...                   # required when provider is openai
# For Anthropic: set ANTHROPIC_API_KEY instead
```

Optional environment variables:

- `GENERIC_AGENT_TEMPERATURE` defaults to `0`.
- `GENERIC_AGENT_BASE_URL` is passed to the OpenAI adapter for compatible
  endpoints.

## Running

Run one scenario at a time to control spend:

```bash
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_minimal.py
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_react.py
GENERIC_AGENT_REAL_LLM=1 uv run pytest tests/integration_real/test_scenario_reflection.py
```

## Adding Providers

Provider-specific imports belong only in `tests/integration_real/conftest.py`.
Add a new branch in `build_chat_model_from_env()` that returns a LangChain
`BaseChatModel`-compatible object. Share `GENERIC_AGENT_PROVIDER`,
`GENERIC_AGENT_MODEL`, and `GENERIC_AGENT_TEMPERATURE` where applicable; use each
vendor’s native API key variable (for example `OPENAI_API_KEY`,
`ANTHROPIC_API_KEY`) inside the provider branch so secrets stay standard across
tooling.

