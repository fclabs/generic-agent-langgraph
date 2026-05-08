# Contributing

## Semantic versioning and breaking changes

This project follows [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html). Per **NFR-005** / **VC-021**:

- A **major** version bump is required for **backward-incompatible** changes to:
  - the public **factory** API (e.g. `create_agent` signature or behavior contract), or
  - the **Runnable** **input/output** schema exposed to callers (keys, message merge rules, `AgentOutput` fields, or normative `completion_status` values).
- Additive, compatible changes use **minor** or **patch** releases as usual.

When opening a PR that introduces a breaking change, include a **migration note** (what changed, how to adapt). For releases, add the note under the new version in **`CHANGELOG.md`** (see the **1.0.0** entry for a template). Maintainers use **`CHANGELOG.md`** and the [pull request template](.github/pull_request_template.md) to enforce this policy.

## Development

- Install: `uv sync --all-groups`
- Lint: `uv run ruff check .`
- Tests (offline): `uv run pytest`
- Docs: `uv run mkdocs build --strict`
