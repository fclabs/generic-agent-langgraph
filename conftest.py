"""Repository-wide pytest hooks (loaded for ``tests/`` and ``examples/``)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool:
    if (
        collection_path.name == "integration_real"
        and collection_path.is_dir()
        and os.environ.get("GENERIC_AGENT_REAL_LLM") != "1"
    ):
        return True
    return False


def pytest_runtest_setup(item: pytest.Item) -> None:
    marker = item.get_closest_marker("real_llm")
    if marker and os.environ.get("GENERIC_AGENT_REAL_LLM") != "1":
        pytest.skip("GENERIC_AGENT_REAL_LLM=1 not set (opt-in for real LLM tests)")
