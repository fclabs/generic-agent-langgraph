import os

import pytest


@pytest.mark.real_llm
def test_real_llm_opt_in_only() -> None:
    assert os.environ.get("GENERIC_AGENT_REAL_LLM")
