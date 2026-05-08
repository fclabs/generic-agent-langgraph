"""Logging helpers and BR-007 contract for ``generic_agent``.

**BR-007**: Handlers at **INFO** and below (``NOTSET``, ``DEBUG`` when the effective
level is INFO on the library logger) must not emit assembled prompt text, raw tool
arguments, or model response bodies. Use counts, opaque ids, or static messages only.

**DEBUG**: Any verbose diagnostics that could include user or model content must be
guarded with ``if logger.isEnabledFor(logging.DEBUG):`` and must document that full
bodies are redacted or omitted unless a future opt-in redaction policy is enabled.
"""

from __future__ import annotations

import logging

LOG_PREFIX = "generic_agent"


def get_logger(suffix: str) -> logging.Logger:
    """Return a ``generic_agent.*`` child logger (suffix e.g. ``graphs.minimal``)."""
    return logging.getLogger(f"{LOG_PREFIX}.{suffix}")
