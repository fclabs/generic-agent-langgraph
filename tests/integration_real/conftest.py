"""Shared fixtures for opt-in real LLM integration tests."""

from __future__ import annotations

import os
from typing import Any, Callable

import pytest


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
        # OPENAI_API_KEY is read by the client when not passed explicitly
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
        # ANTHROPIC_API_KEY is read by the client when not passed explicitly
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

    def bind_tools(self, tools: Any, **kwargs: Any) -> "_BoundCountingChatModel":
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


@pytest.fixture
def real_chat_model_factory() -> Callable[[], Any]:
    return build_chat_model_from_env


@pytest.fixture
def counting_chat_model_factory(
    real_chat_model_factory: Callable[[], Any],
) -> Callable[[], CountingChatModel]:
    def _make() -> CountingChatModel:
        return CountingChatModel(real_chat_model_factory())

    return _make

