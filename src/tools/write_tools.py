"""Writable file tools — write_file / edit_file / delete_file with governance approval (v0.3.0)."""
from __future__ import annotations

from pathlib import Path

from .base import BaseTool, ToolResult
from .path_utils import resolve_path as _resolve_path, is_outside_workspace as _is_outside_workspace


class WriteFileTool(BaseTool):
    """Write content to a file within the workspace."""

    name = "write_file"
    description = "Write content to a file within the workspace. Creates parent directories if needed."
    risk_level = "moderate"
    role_required = "developer"
    idempotent = False
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path to the file within the workspace (will be created/overwritten)",
            },
            "content": {
                "type": "string",
                "description": "Content to write to the file",
            },
        },
        "required": ["path", "content"],
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str, content: str = "", _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]  # noqa: E501
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(content, encoding="utf-8")
            return ToolResult(
                success=True,
                data={
                    "path": str(resolved.relative_to(self.workspace)),
                    "size": len(content),
                    "lines": content.count("\n") + 1,
                    "message": f"Wrote {len(content)} bytes to {path}",
                },
            )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))
        except PermissionError:
            return ToolResult(success=False, error=f"Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, error=f"Write error: {e}")


class EditFileTool(BaseTool):
    """Edit lines in a file using old→new string replacement."""

    name = "edit_file"
    description = "Replace text in a file. Searches for `old_string` and replaces with `new_string`. Only replaces the first occurrence."  # noqa: E501
    risk_level = "moderate"
    role_required = "developer"
    idempotent = False
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path to the file within the workspace",
            },
            "old_string": {
                "type": "string",
                "description": "The exact text string to search for and replace",
            },
            "new_string": {
                "type": "string",
                "description": "The replacement text",
            },
            "create_if_missing": {
                "type": "boolean",
                "description": "If true, create the file with new_string when path doesn't exist",
                "default": False,
            },
        },
        "required": ["path", "old_string", "new_string"],
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(  # type: ignore[override]
        self,
        path: str,
        old_string: str,
        new_string: str = "",
        create_if_missing: bool = False,
        _allow_outside: bool = False,
    ) -> ToolResult:
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )

            # Create if missing mode
            if not resolved.exists():
                if create_if_missing:
                    resolved.parent.mkdir(parents=True, exist_ok=True)
                    resolved.write_text(new_string, encoding="utf-8")
                    return ToolResult(
                        success=True,
                        data={
                            "path": str(resolved.relative_to(self.workspace)),
                            "action": "created",
                            "size": len(new_string),
                            "message": f"Created {path} with provided content",
                        },
                    )
                else:
                    return ToolResult(success=False, error=f"File not found: {path}")

            current = resolved.read_text(encoding="utf-8")
            if old_string not in current:
                return ToolResult(
                    success=False,
                    error=f"old_string not found in {path}. The exact text to replace must exist in the file.",
                )

            new_content = current.replace(old_string, new_string, 1)
            lines_changed = old_string.count("\n") + 1

            resolved.write_text(new_content, encoding="utf-8")
            return ToolResult(
                success=True,
                data={
                    "path": str(resolved.relative_to(self.workspace)),
                    "action": "edited",
                    "size": len(new_content),
                    "size_diff": len(new_content) - len(current),
                    "lines_changed": lines_changed,
                    "message": f"Replaced text in {path} ({lines_changed} lines changed)",
                },
            )
        except ValueError as e:
            return ToolResult(success=False, error=str(e))
        except PermissionError:
            return ToolResult(success=False, error=f"Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, error=f"Edit error: {e}")


class DeleteFileTool(BaseTool):
    """Delete a file or empty directory from the filesystem."""

    name = "delete_file"
    description = (
        "Permanently delete a file or empty directory. Use with caution — this cannot be undone. "
        "For a non-empty directory, delete its contents first, then delete the directory."
    )
    risk_level = "moderate"
    role_required = "developer"
    idempotent = False
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file or empty directory to delete",
            },
        },
        "required": ["path"],
    }

    def __init__(self, workspace: str = "."):
        self.workspace = Path(workspace).resolve()

    async def execute(self, path: str, _allow_outside: bool = False) -> ToolResult:  # type: ignore[override]
        try:
            resolved = _resolve_path(path, self.workspace, allow_outside=_allow_outside)
            if not _allow_outside and _is_outside_workspace(resolved, self.workspace):
                return ToolResult(
                    success=False,
                    error=f"POLICY_BLOCK: Path '{path}' is outside workspace ({self.workspace})",
                )
            if not resolved.exists():
                return ToolResult(success=False, error=f"Not found: {path}")

            if resolved.is_file():
                file_size = resolved.stat().st_size
                resolved.unlink()
                return ToolResult(
                    success=True,
                    data={
                        "path": str(path),
                        "type": "file",
                        "bytes_freed": file_size,
                        "message": f"Deleted file {path} ({file_size} bytes)",
                    },
                )

            if resolved.is_dir():
                try:
                    resolved.rmdir()
                    return ToolResult(
                        success=True,
                        data={
                            "path": str(path),
                            "type": "directory",
                            "message": f"Deleted empty directory {path}",
                        },
                    )
                except OSError:
                    return ToolResult(
                        success=False,
                        error=f"Directory not empty: {path}. Delete its contents first, then retry.",
                    )

            return ToolResult(success=False, error=f"Not a file or directory: {path}")
        except ValueError as e:
            return ToolResult(success=False, error=str(e))
        except PermissionError:
            return ToolResult(success=False, error=f"Permission denied: {path}")
        except Exception as e:
            return ToolResult(success=False, error=f"Delete error: {e}")
