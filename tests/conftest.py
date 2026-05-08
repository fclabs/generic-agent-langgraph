import os

import pytest


def pytest_runtest_setup(item: pytest.Item) -> None:
    marker = item.get_closest_marker("real_llm")
    if marker and not os.environ.get("GENERIC_AGENT_REAL_LLM"):
        pytest.skip("GENERIC_AGENT_REAL_LLM not set (opt-in for real LLM tests)")
