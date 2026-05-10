"""Example: single-shot summarization (minimal / auto, no tools).

LangSmith tracing (required when running with a live key):
Load the following from the same ``.env`` file as your provider API key::

    LANGCHAIN_TRACING_V2=true
    LANGCHAIN_API_KEY=ls__...
    LANGCHAIN_PROJECT=generic-agent-dev
    # LANGCHAIN_ENDPOINT=https://api.smith.langchain.com  # omit for default SaaS

See README.md — LangSmith tracing for the full variable table.
"""

from __future__ import annotations

from langchain_core.runnables import Runnable

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


def build_summarization_agent(model: Runnable) -> Runnable:
    """Return a compiled graph that summarizes user text in one primary phase."""
    config = AgentConfig(
        agent_mode="auto",
        role_persona="You are a precise summarization assistant.",
        instructions_task=(
            "Summarize the user's message in at most three short bullet points. "
            "Use plain text bullets."
        ),
        tools=(),
    )
    return create_agent(config, model)


if __name__ == "__main__":
    from langchain_core.messages import HumanMessage

    from examples._repo_path import ensure_repo_root_importable

    ensure_repo_root_importable()

    from tests.integration_real.live_llm_env import (
        build_chat_model_from_env,
        exit_if_live_example_prereqs_missing,
    )

    exit_if_live_example_prereqs_missing("examples.simple_summarization")
    agent = build_summarization_agent(build_chat_model_from_env())
    result = agent.invoke(
        {"messages": [HumanMessage(content="Summarize: cats and dogs as pets.")]}
    )
    print(result["output"].text)
