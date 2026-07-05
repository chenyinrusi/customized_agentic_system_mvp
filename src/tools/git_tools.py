"""Read-only Git tools for MVP Phase 2."""
from __future__ import annotations

import subprocess
from pathlib import Path

from .base import BaseTool, ToolResult
from .path_utils import resolve_path as _resolve_path, is_outside_workspace as _is_outside_workspace


def _run_git(args: list[str], cwd: str = ".") -> tuple[str, str, int]:
    """Run a git command and return (stdout, stderr, returncode)."""
    try:
        result = subprocess.run(
            ["git"] + args,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=cwd,
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "Git command timed out", -1
    except FileNotFoundError:
        return "", "Git not found. Is it installed?", -1
    except Exception as e:
        return "", str(e), -1


class GitStatusTool(BaseTool):
    """Show the working tree status."""

    name = "git_status"
    description = "Show the working tree status (modified, staged, untracked files)."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the git repository (default: current directory)",
                "default": ".",
            },
        },
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str = ".", _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))

        stdout, stderr, rc = _run_git(["status", "--porcelain"], cwd=str(resolved))
        if rc != 0:
            return ToolResult(success=False, error=stderr.strip() or "Git status failed")

        lines = [line for line in stdout.splitlines() if line.strip()]
        return ToolResult(success=True, data={"status": lines, "count": len(lines)})


class GitLogTool(BaseTool):
    """Show the git commit log."""

    name = "git_log"
    description = "Show the recent git commit log, with optional count limit."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "count": {
                "type": "integer",
                "description": "Number of recent commits to show (default: 10)",
                "default": 10,
            },
            "path": {
                "type": "string",
                "description": "Path to the git repository (default: current directory)",
                "default": ".",
            },
        },
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, count: int = 10, path: str = ".", _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]  # noqa: E501
        if count <= 0:
            return ToolResult(success=False, error="count must be positive")
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))

        stdout, stderr, rc = _run_git(
            ["log", f"--max-count={count}", "--oneline", "--no-decorate"],
            cwd=str(resolved),
        )
        if rc != 0:
            return ToolResult(success=False, error=stderr.strip() or "Git log failed")

        commits = [line.strip() for line in stdout.splitlines() if line.strip()]
        return ToolResult(success=True, data={"commits": commits, "count": len(commits)})


class GitDiffTool(BaseTool):
    """Show uncommitted changes."""

    name = "git_diff"
    description = "Show uncommitted changes (diff) in the working tree."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Repository path (default: current directory)",
                "default": ".",
            },
            "stat": {
                "type": "boolean",
                "description": "Show diffstat instead of full diff (default: true)",
                "default": True,
            },
        },
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str = ".", stat: bool = True, _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]  # noqa: E501
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))

        args = ["diff"]
        if stat:
            args.append("--stat")
        stdout, stderr, rc = _run_git(args, cwd=str(resolved))
        if rc != 0:
            return ToolResult(success=False, error=stderr.strip() or "Git diff failed")

        lines = [line for line in stdout.splitlines() if line.strip()]
        return ToolResult(success=True, data={"diff": lines, "count": len(lines)})


class GitBranchTool(BaseTool):
    """List git branches."""

    name = "git_branch"
    description = "List git branches and show which one is current."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Repository path (default: current directory)",
                "default": ".",
            },
        },
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str = ".", _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))

        stdout, stderr, rc = _run_git(["branch", "--list"], cwd=str(resolved))
        if rc != 0:
            return ToolResult(success=False, error=stderr.strip() or "Git branch failed")

        branches = []
        for line in stdout.splitlines():
            line = line.strip()
            if line:
                is_current = line.startswith("*")
                branches.append({
                    "name": line.lstrip("* ").strip(),
                    "current": is_current,
                })

        return ToolResult(success=True, data={"branches": branches, "count": len(branches)})