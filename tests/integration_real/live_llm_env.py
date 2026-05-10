"""Shared live LLM wiring for ``integration_real`` and ``examples`` tests."""

from __future__ import annotations

import os
import sys
from typing import Any

import pytest


def langsmith_tracing_problems() -> list[str]:
    """Return human-readable problems when LangSmith tracing env is invalid."""
    problems: list[str] = []

    tracing_v2 = os.environ.get("LANGCHAIN_TRACING_V2", "")
    if tracing_v2 != "true":
        problems.append(
            f"LANGCHAIN_TRACING_V2 must be exactly 'true' (got {tracing_v2!r})"
        )

    for var in ("LANGCHAIN_API_KEY", "LANGCHAIN_PROJECT"):
        if not os.environ.get(var, "").strip():
            problems.append(f"{var} is missing or empty")

    return problems


def require_langsmith_tracing_for_live_tests(*, context: str) -> None:
    """Fail fast when tracing is not fully configured."""
    problems = langsmith_tracing_problems()
    if problems:
        pytest.fail(
            f"LangSmith tracing is not fully configured for {context}.\n"
            "Set the following in your environment (or .env file):\n\n"
            + "\n".join(f"  • {p}" for p in problems)
            + "\n\nSee README.md — LangSmith tracing section for details.",
            pytrace=False,
        )


def assert_provider_model_env() -> None:
    """Require model id from env (provider keys are read by vendor clients)."""
    if not os.environ.get("GENERIC_AGENT_MODEL", "").strip():
        pytest.fail(
            "GENERIC_AGENT_MODEL is missing or empty "
            "(required for live example / integration tests).",
            pytrace=False,
        )


def exit_if_live_example_prereqs_missing(program: str) -> None:
    """For ``python -m examples.*``: validate env and exit non-zero if unusable."""
    problems = langsmith_tracing_problems()
    if problems:
        print(
            f"{program}: LangSmith tracing is not configured:\n"
            + "\n".join(f"  • {p}" for p in problems),
            file=sys.stderr,
        )
        raise SystemExit(2)
    if os.environ.get("GENERIC_AGENT_REAL_LLM") != "1":
        print(
            f"{program}: set GENERIC_AGENT_REAL_LLM=1 for live runs.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if not os.environ.get("GENERIC_AGENT_MODEL", "").strip():
        print(f"{program}: set GENERIC_AGENT_MODEL.", file=sys.stderr)
        raise SystemExit(2)


def _provider() -> str:
    return os.environ.get("GENERIC_AGENT_PROVIDER", "openai").strip().lower()


def build_chat_model_from_env() -> Any:
    """Build a LangChain chat model from env without coupling graph code to vendors."""
    provider = _provider()
    model = os.environ["GENERIC_AGENT_MODEL"]
    temperature = float(os.environ.get("GENERIC_AGENT_TEMPERATURE", "0"))
    base_url = os.environ.get("GENERIC_AGENT_BASE_URL")

    if provider == "openai":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise pytest.UsageError(
                "Install dev dependencies (LangChain OpenAI) with "
                "`uv sync --all-groups` to use provider 'openai'."
            ) from exc

        kwargs: dict[str, Any] = {
            "model": model,
            "temperature": temperature,
        }
        if base_url:
            kwargs["base_url"] = base_url
        return ChatOpenAI(**kwargs)

    if provider == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:
            raise pytest.UsageError(
                "Install dev dependencies (LangChain Anthropic) with "
                "`uv sync --all-groups` to use provider 'anthropic'."
            ) from exc

        kwargs = {
            "model": model,
            "temperature": temperature,
        }
        return ChatAnthropic(**kwargs)

    raise pytest.UsageError(
        "Unsupported GENERIC_AGENT_PROVIDER "
        f"{provider!r}; supported providers: openai, anthropic"
    )


class CountingChatModel:
    """Spy wrapper that counts graph delegations while preserving model behavior."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.invocations = 0

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self.invocations += 1
        return self._inner.invoke(input, config=config, **kwargs)

    async def ainvoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self.invocations += 1
        return await self._inner.ainvoke(input, config=config, **kwargs)

    def bind_tools(self, tools: Any, **kwargs: Any) -> _BoundCountingChatModel:
        return _BoundCountingChatModel(self._inner.bind_tools(tools, **kwargs), self)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class _BoundCountingChatModel:
    def __init__(self, inner: Any, parent: CountingChatModel) -> None:
        self._inner = inner
        self._parent = parent

    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self._parent.invocations += 1
        return self._inner.invoke(input, config=config, **kwargs)

    async def ainvoke(self, input: Any, config: Any = None, **kwargs: Any) -> Any:
        self._parent.invocations += 1
        return await self._inner.ainvoke(input, config=config, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)
