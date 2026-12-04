"""
Path helpers and small I/O utilities for scripts.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def repo_root() -> Path:
    """Return the repository root (parent of ``src/``)."""
    return Path(__file__).resolve().parents[2]


def results_dir() -> Path:
    path = repo_root() / "results"
    path.mkdir(parents=True, exist_ok=True)
    return path


def bound_results_dir(max_iter: int) -> Path:
    """Directory for a given iteration bound.

    The preprint snapshot at ``B=500`` stays in ``results/``.
    Extended bounds (``1000``, ``1500``, …) are written to ``results/b{max_iter}/``
    so they do not overwrite that snapshot.
    """
    root = results_dir()
    if max_iter == 500:
        return root
    path = root / f"b{max_iter}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_processed_dir() -> Path:
    path = repo_root() / "data" / "processed"
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(obj: Any, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))
