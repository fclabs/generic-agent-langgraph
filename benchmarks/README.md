# Minimal-mode latency benchmark (NFR-003 / VC-020)

## Declared CI runner class

GitHub Actions **`ubuntu-latest`** (x86_64, GitHub-hosted Linux). The threshold in `bench_minimal.py` (median orchestration overhead ≤ 50 ms) is validated on this class.

## Methodology

`bench_minimal.py` compares:

1. **Bare stub**: one `stub.invoke(...)` with the same message list the minimal graph merges (system channel + user turn).
2. **Minimal runnable**: `build_minimal_graph(config, stub).invoke({"messages": [...]})` using the same stub.

Warmup iterations reduce one-off import/compile jitter. Reported **overhead** is `median(runnable) − median(bare)` over repeated samples (no network; deterministic stub).

## Skip / failure on different hardware

If you run the script on a **demonstrably different** class (for example a heavily loaded shared host, small ARM SBC, or VM with noisy neighbors), medians can exceed 50 ms even when the library is healthy. In that case:

- Treat the result as **environmental**, not necessarily a product regression.
- Prefer re-running on the declared `ubuntu-latest` CI image (or a comparable x86_64 Linux host) before changing code or thresholds.

The CI workflow documents the same expectation inline.
