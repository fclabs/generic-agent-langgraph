# Changelog

All notable changes to this project will be documented in this file.

## Versioning policy

This project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html) (see NFR-005 in the product spec). **Breaking changes to public factory function signatures or to Runnable graph input/output contracts require a major version bump.** Additive features and backward-compatible fixes use minor and patch versions respectively.

## [1.0.0] — 2026-05-08

### Added

- Complete integration documentation (README): factory/`AgentConfig` reference, FR-009 message and `SystemMessage` contract, tool contract, XML vs Markdown, completion status matrix, real-LLM test instructions, NFR-007 concurrency guidance.
- MkDocs stub (`mkdocs.yml`, `docs/index.md`) and CI `mkdocs build --strict` step (VC-026).
- Contributing guide and pull request template referencing major semver policy for factory and Runnable I/O breaks (VC-021).

### Migration note template (use on future major bumps)

When **2.0.0** (or any major) introduces breaking factory or Runnable I/O changes, add a subsection under that version, for example:

```markdown
### Migration from 1.x

- **Change:** …
- **Action for callers:** …
```

Replace the placeholder bullets with the concrete signature/schema deltas and the recommended upgrade steps.
