"""Read-only file tools for MVP Phase 2."""
from __future__ import annotations

from pathlib import Path

from .base import BaseTool, ToolResult
from .path_utils import resolve_path as _resolve_path, is_outside_workspace as _is_outside_workspace


class ReadFileTool(BaseTool):
    """Read a file's content, with truncation at max_lines."""

    name = "read_file"
    description = "Read the contents of a file. Returns up to max_lines lines."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path to the file within the workspace",
            },
            "max_lines": {
                "type": "integer",
                "description": "Maximum number of lines to return (default 200)",
                "default": 200,
            },
        },
        "required": ["path"],
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str, max_lines: int = 200, _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]  # noqa: E501
        if max_lines < 0:
            return ToolResult(success=False, error="max_lines must be non-negative")
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
            if not resolved.exists():
                return ToolResult(success=False, error=f"File not found: {path}")
            if not resolved.is_file():
                return ToolResult(success=False, error=f"Not a file: {path}")

            text = resolved.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            truncated = len(lines) > max_lines
            if truncated:
                content = "\n".join(lines[:max_lines])
            else:
                content = text

            return ToolResult(
                success=True,
                data={
                    "content": content,
                    "lines": min(len(lines), max_lines),
                    "total_lines": len(lines),
                    "truncated": truncated,
                },
            )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))
        except Exception as e:
            return ToolResult(success=False, error=f"Read error: {e}")


class ListDirTool(BaseTool):
    """List entries in a directory."""

    name = "list_dir"
    description = "List files and directories in a given path. Returns names and types."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative directory path within the workspace (default: '.')",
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
            if not resolved.exists():
                return ToolResult(success=False, error=f"Directory not found: {path}")
            if not resolved.is_dir():
                return ToolResult(success=False, error=f"Not a directory: {path}")

            entries = []
            for entry in sorted(resolved.iterdir()):
                entries.append({
                    "name": entry.name,
                    "type": "dir" if entry.is_dir() else "file",
                })

            return ToolResult(success=True, data={"entries": entries, "count": len(entries)})
        except ValueError as e:
            return ToolResult(success=False, error=str(e))
        except PermissionError:
            return ToolResult(success=False, error=f"Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, error=f"List error: {e}")


class SearchContentTool(BaseTool):
    """Search file contents for a regex pattern within the workspace."""

    name = "search_content"
    description = "Search file contents using a regular expression pattern. Returns matching lines with context."
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Regular expression pattern to search for",
            },
            "path": {
                "type": "string",
                "description": "Relative directory or file path to search within (default: '.')",
                "default": ".",
            },
            "include": {
                "type": "string",
                "description": "File glob pattern to include (e.g. '*.py', '*.md'). Default: all files",
                "default": "",
            },
            "max_results": {
                "type": "integer",
                "description": "Maximum number of results to return (default: 50)",
                "default": 50,
            },
        },
        "required": ["pattern"],
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, pattern: str, path: str = ".", include: str = "", max_results: int = 50, _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]  # noqa: E501
        import re

        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            return ToolResult(success=False, error=f"Invalid regex pattern: {e}")

        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
            if not resolved.exists():
                return ToolResult(success=False, error=f"Path not found: {path}")
        except ValueError as e:
            return ToolResult(success=False, error=str(e))

        matches = []
        files_to_search: list[Path] = []

        if resolved.is_file():
            files_to_search = [resolved]
        else:
            for f in resolved.rglob("*"):
                if f.is_file():
                    # Skip common non-text and binary dirs
                    if any(
                        p.startswith(".")
                        or p in ("node_modules", "__pycache__", ".next", "dist", "build", "target", "vendor", ".git")
                        for p in f.parts
                    ):
                        continue
                    if include:
                        from fnmatch import fnmatch
                        if not fnmatch(f.name, include):
                            continue
                    files_to_search.append(f)
                    if len(files_to_search) >= 500:
                        break

        for filepath in files_to_search:
            try:
                text = filepath.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            lines = text.splitlines()
            for i, line in enumerate(lines, 1):
                if regex.search(line):
                    matches.append({
                        "file": str(filepath.relative_to(self.workspace)),
                        "line": i,
                        "content": line.strip()[:200],
                    })
                    if len(matches) >= max_results:
                        break
            if len(matches) >= max_results:
                break

        return ToolResult(
            success=True,
            data={
                "matches": matches,
                "count": len(matches),
                "truncated": len(matches) >= max_results,
                "files_searched": min(len(files_to_search), 500),
            },
        )