#!/usr/bin/env python3
"""NFR-003 / VC-020: minimal graph overhead vs bare stub (no network).

Median wall time of ``build_minimal_graph(...).invoke(...)`` minus a single
``stub.invoke(merged_messages)`` must be ≤ 50 ms on the runner class documented in
``benchmarks/README.md``.
"""

from __future__ import annotations

import statistics
import sys
import time

from langchain_core.messages import AIMessage, HumanMessage

from generic_agent.config import AgentConfig
from generic_agent.graphs.minimal import _merge_system_channel, build_minimal_graph
from generic_agent.prompt import assemble

_OVERHEAD_MAX_SEC = 0.05
_WARMUP = 40
_SAMPLES = 80


class _BenchStub:
    """Deterministic stub with stable ``invoke`` cost."""

    def invoke(self, messages: object) -> AIMessage:
        return AIMessage(content="bench-ok")

    async def ainvoke(self, messages: object) -> AIMessage:
        return self.invoke(messages)


def main() -> int:
    config = AgentConfig(agent_mode="minimal", role_persona="bench-role")
    system_text = assemble(config.to_prompt_config())
    stub = _BenchStub()
    graph = build_minimal_graph(config, stub)
    user_messages = [HumanMessage(content="bench-user")]
    merged = _merge_system_channel(user_messages, system_text)

    def bare() -> None:
        stub.invoke(merged)

    def minimal_runnable() -> None:
        graph.invoke({"messages": [HumanMessage(content="bench-user")]})

    for _ in range(_WARMUP):
        bare()
        minimal_runnable()

    bare_times: list[float] = []
    full_times: list[float] = []
    for _ in range(_SAMPLES):
        t0 = time.perf_counter()
        bare()
        bare_times.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        minimal_runnable()
        full_times.append(time.perf_counter() - t0)

    med_bare = statistics.median(bare_times)
    med_full = statistics.median(full_times)
    overhead = med_full - med_bare
    max_ms = _OVERHEAD_MAX_SEC * 1000
    print(
        f"median bare stub: {med_bare * 1000:.3f} ms; "
        f"median minimal runnable: {med_full * 1000:.3f} ms; "
        f"median overhead: {overhead * 1000:.3f} ms (max {max_ms:.0f} ms)"
    )
    if overhead > _OVERHEAD_MAX_SEC:
        print(
            "FAIL: overhead exceeds NFR-003 on this machine — "
            "see benchmarks/README.md for runner-class and skip guidance.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
