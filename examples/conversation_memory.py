"""Example: multi-turn dialogue via caller-maintained messages (short-term memory).

LangSmith tracing (required when running with a live key):
Load the following from the same ``.env`` file as your provider API key::

    LANGCHAIN_TRACING_V2=true
    LANGCHAIN_API_KEY=ls__...
    LANGCHAIN_PROJECT=generic-agent-dev
    # LANGCHAIN_ENDPOINT=https://api.smith.langchain.com  # omit for default SaaS

See README.md — LangSmith tracing for the full variable table.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import Runnable

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent


def build_conversation_agent(model: Runnable) -> Runnable:
    """Return a compiled graph for multi-turn chat; the caller owns the message list."""
    config = AgentConfig(
        agent_mode="auto",
        role_persona="You are a helpful, concise assistant.",
        instructions_task="Use prior turns in the thread for context when answering.",
        tools=(),
    )
    return create_agent(config, model)


class ConversationSession:
    """Keeps short-term memory as LangChain messages (no library persistence)."""

    def __init__(self, agent: Runnable) -> None:
        self._agent = agent
        self.messages: list[HumanMessage | AIMessage] = []

    def say(self, user_text: str) -> str:
        self.messages.append(HumanMessage(content=user_text))
        result = self._agent.invoke({"messages": self.messages})
        reply = result["output"].text
        self.messages.append(AIMessage(content=reply))
        return reply


if __name__ == "__main__":
    from examples._repo_path import ensure_repo_root_importable

    ensure_repo_root_importable()

    from tests.integration_real.live_llm_env import (
        build_chat_model_from_env,
        exit_if_live_example_prereqs_missing,
    )

    exit_if_live_example_prereqs_missing("examples.conversation_memory")
    agent = build_conversation_agent(build_chat_model_from_env())
    session = ConversationSession(agent)
    print(session.say("My name is Ada."))
    print(session.say("What is my name?"))
