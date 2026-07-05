"""Shared path safety utilities — used by all tool modules."""
from __future__ import annotations

from pathlib import Path


def resolve_path(path: str, workspace: Path, allow_outside: bool = False) -> Path:
    """Resolve a path relative to workspace.

    Raises ValueError for absolute paths unless allow_outside is True
    (user explicitly approved outside-workspace access).
    """
    p = Path(path)
    if p.is_absolute():
        if allow_outside:
            return p.resolve(strict=False)
        raise ValueError(f"Absolute paths not allowed: {path}")
    return (workspace / p).resolve(strict=False)


def is_outside_workspace(path: Path, workspace: Path) -> bool:
    """Check whether a resolved path falls outside the workspace.

    Returns True if the path escapes the workspace directory.
    """
    try:
        path.resolve().relative_to(workspace.resolve())
        return False
    except (ValueError, OSError):
        return True
