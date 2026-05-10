"""Shared fixtures for opt-in real LLM integration tests."""

from __future__ import annotations

from typing import Any, Callable

import pytest

from tests.integration_real.live_llm_env import (
    CountingChatModel,
    build_chat_model_from_env,
    require_langsmith_tracing_for_live_tests,
)


@pytest.fixture(scope="session", autouse=True)
def require_tracing() -> None:
    """Fail fast if LangSmith tracing is not fully configured (VC-101)."""
    require_langsmith_tracing_for_live_tests(
        context="real LLM integration tests (GENERIC_AGENT_REAL_LLM=1)",
    )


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
