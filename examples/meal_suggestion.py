"""Example: ReAct meal planner with datetime tool and inspect-based milk scan.

Optional LLM reflection is configurable via ``enable_reflection``.

LangSmith tracing (required when running with a live key):
Load the following from the same ``.env`` file as your provider API key::

    LANGCHAIN_TRACING_V2=true
    LANGCHAIN_API_KEY=ls__...
    LANGCHAIN_PROJECT=generic-agent-dev
    # LANGCHAIN_ENDPOINT=https://api.smith.langchain.com  # omit for default SaaS

See README.md — LangSmith tracing for the full variable table.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.runnables import Runnable
from langchain_core.tools import tool

from generic_agent.config import AgentConfig
from generic_agent.factory import create_agent

# Keyword list is illustrative only (BR-203 / A-202 in specs/03-examples-and-usage.md).
MILK_KEYWORDS: tuple[str, ...] = (
    "milk",
    "cream",
    "butter",
    "cheese",
    "yogurt",
    "whey",
    "ghee",
)


@dataclass(frozen=True)
class Recipe:
    """Structured meal proposal for deterministic checks."""

    name: str
    ingredients: tuple[str, ...]


def recipe_has_no_milk_via_inspect(recipe: object) -> bool:
    """Scan iterable fields on *recipe* for milk keywords using :mod:`inspect`.

    Uses :func:`inspect.getmembers` so validation is driven by runtime object shape
    rather than ad hoc attribute names only.
    """
    for name, value in inspect.getmembers(recipe):
        if name.startswith("_"):
            continue
        if isinstance(value, (list, tuple)):
            for item in value:
                lowered = str(item).lower()
                if any(k in lowered for k in MILK_KEYWORDS):
                    return False
    return True


@tool
def get_local_hour(tz_name: str = "UTC") -> str:
    """Return the current hour (0-23) and ISO timestamp for an IANA timezone name."""
    tz = ZoneInfo(tz_name)
    now = datetime.now(tz)
    return f"hour={now.hour} tz={tz_name} iso={now.isoformat(timespec='seconds')}"


def build_meal_agent(model: Runnable, *, enable_reflection: bool = False) -> Runnable:
    """ReAct agent with optional LLM reflection (advisory only for allergens)."""
    reflection_instructions = None
    if enable_reflection:
        reflection_instructions = (
            "Review the assistant's last meal suggestion. "
            "If any ingredient clearly contains milk or common dairy "
            "(milk, cream, butter, cheese, yogurt, whey, ghee), reply REJECT "
            "and propose a dairy-free alternative. Otherwise reply APPROVED "
            "and restate the meal briefly."
        )

    config = AgentConfig(
        agent_mode="react",
        role_persona="You are a practical meal-planning assistant.",
        instructions_task=(
            "Call get_local_hour once if you need the current hour. "
            "Then suggest one concrete meal with a short comma-separated "
            "ingredient list."
        ),
        tools=(get_local_hour,),
        max_react_iterations=6,
        reflection_instructions=reflection_instructions,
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

    exit_if_live_example_prereqs_missing("examples.meal_suggestion")
    agent = build_meal_agent(build_chat_model_from_env(), enable_reflection=False)
    result = agent.invoke({"messages": [HumanMessage(content="Suggest lunch.")]})
    print(result["output"].text)
