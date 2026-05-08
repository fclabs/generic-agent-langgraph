## Summary

<!-- What does this PR change and why? -->

## Semver / compatibility (NFR-005, VC-021)

- [ ] This PR does **not** break the public factory API or Runnable I/O contract, **or**
- [ ] This PR is **breaking** and targets a **major** release; I have added a **migration note** to `CHANGELOG.md` (see the **1.0.0** section for a template).

**Breaking** here means incompatible changes to `create_agent` / `AgentConfig` contracts callers rely on, or to Runnable input/output (message merge, `output` / `AgentOutput`, or documented `completion_status` values).

## Checklist

- [ ] `uv run ruff check .` passes
- [ ] `uv run pytest` passes (offline)
- [ ] If documentation changed: `uv run mkdocs build --strict` passes
