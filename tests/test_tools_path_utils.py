"""Tests for tools/path_utils.py — path resolution and workspace boundary checks."""
import os
import pytest
from pathlib import Path
from src.tools.path_utils import resolve_path, is_outside_workspace


def _abs(path: str) -> Path:
    """Return an absolute path form that works on both Windows and Unix."""
    p = Path(path)
    if os.name == "nt" and not p.drive:
        # On Windows, /foo is relative — prepend C:
        return Path("C:" + path).resolve()
    return p.resolve()


class TestResolvePath:
    @pytest.fixture
    def ws(self):
        if os.name == "nt":
            return Path(r"C:\workspace").resolve()
        return Path("/workspace").resolve()

    def test_relative_path_inside_workspace(self, ws):
        resolved = resolve_path("subdir/file.txt", ws)
        expected = (ws / "subdir/file.txt").resolve()
        assert resolved == expected

    def test_relative_path_with_dotdots_resolves(self, ws):
        resolved = resolve_path("../outside.txt", ws)
        # ws/../outside.txt → outside.txt one level above ws
        expected = (ws / "../outside.txt").resolve()
        assert resolved == expected

    def test_absolute_path_raises_valueerror(self, ws):
        abs_p = str(_abs("/etc/passwd"))
        with pytest.raises(ValueError, match="Absolute paths not allowed"):
            resolve_path(abs_p, ws)

    def test_absolute_path_with_allow_outside(self, ws):
        abs_p = str(_abs("/etc/passwd"))
        resolved = resolve_path(abs_p, ws, allow_outside=True)
        assert str(resolved) == str(Path(abs_p).resolve())

    def test_absolute_path_windows_with_allow_outside(self):
        if os.name != "nt":
            pytest.skip("Windows-only test")
        ws = Path(r"C:\workspace").resolve()
        resolved = resolve_path(r"E:\other\file.txt", ws, allow_outside=True)
        assert str(resolved) == str(Path(r"E:\other\file.txt").resolve())

    def test_absolute_path_windows_raises_without_allow_outside(self):
        if os.name != "nt":
            pytest.skip("Windows-only test")
        ws = Path(r"C:\workspace").resolve()
        with pytest.raises(ValueError, match="Absolute paths not allowed"):
            resolve_path(r"E:\other\file.txt", ws)


class TestIsOutsideWorkspace:
    @pytest.fixture
    def ws(self):
        if os.name == "nt":
            return Path(r"C:\workspace").resolve()
        return Path("/workspace").resolve()

    def test_path_inside(self, ws):
        assert is_outside_workspace(ws / "file.txt", ws) is False

    def test_path_outside(self, ws):
        outside = ws.parent / "outside" / "file.txt"
        assert is_outside_workspace(outside, ws) is True

    def test_path_is_workspace_itself(self, ws):
        assert is_outside_workspace(ws, ws) is False

    def test_subdir_inside(self, ws):
        assert is_outside_workspace(ws / "sub/deep/file.txt", ws) is False
