"""Pytest hooks for examples/."""

from __future__ import annotations

import contextlib
from typing import Any, Callable

import pytest
from tests.integration_real.live_llm_env import (
    CountingChatModel,
    assert_provider_model_env,
    build_chat_model_from_env,
    require_langsmith_tracing_for_live_tests,
)


@pytest.fixture(scope="session", autouse=True)
def _cleanup_langsmith_after_examples_session() -> None:
    """Stop LangSmith background threads before interpreter shutdown."""
    yield
    import langsmith.run_trees as ls_run_trees

    client = ls_run_trees._CLIENT  # noqa: SLF001
    if client is None:
        return
    with contextlib.suppress(Exception):
        client.cleanup(timeout=30)


@pytest.fixture
def real_chat_model() -> Any:
    """Live chat model from env (``GENERIC_AGENT_*`` + vendor API keys)."""
    require_langsmith_tracing_for_live_tests(context="examples (live LLM tests)")
    assert_provider_model_env()
    return build_chat_model_from_env()


@pytest.fixture
def counting_chat_model_factory() -> Callable[[], CountingChatModel]:
    """Factory producing a counting wrapper around a fresh live chat model."""

    def _make() -> CountingChatModel:
        require_langsmith_tracing_for_live_tests(context="examples (live LLM tests)")
        assert_provider_model_env()
        return CountingChatModel(build_chat_model_from_env())

    return _make
