"""Ensure repository root is on ``sys.path`` for ``python -m examples.*`` runs."""

from __future__ import annotations

import sys
from pathlib import Path


def ensure_repo_root_importable() -> Path:
    root = Path(__file__).resolve().parents[1]
    sroot = str(root)
    if sroot not in sys.path:
        sys.path.insert(0, sroot)
    return root
