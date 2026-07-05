"""Tests for tools/file_tools.py — ReadFileTool, ListDirTool, SearchContentTool."""
import pytest
from pathlib import Path
from src.tools.file_tools import ReadFileTool, ListDirTool, SearchContentTool


class TestReadFileTool:
    @pytest.mark.asyncio
    async def test_read_existing_file(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("hello.txt")
        assert result.success is True
        assert "Hello World" in result.data["content"]
        assert result.data["total_lines"] == 5

    @pytest.mark.asyncio
    async def test_read_with_max_lines(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("hello.txt", max_lines=2)
        assert result.success is True
        assert result.data["truncated"] is True
        assert result.data["lines"] == 2

    @pytest.mark.asyncio
    async def test_read_nonexistent_file(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("nonexistent.txt")
        assert result.success is False
        assert "File not found" in result.error

    @pytest.mark.asyncio
    async def test_read_directory_as_file(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("sub")
        assert result.success is False
        assert "Not a file" in result.error

    @pytest.mark.asyncio
    async def test_read_outside_workspace(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("../outside.txt")
        # Either POLICV_BLOCK or ValueError depending on path resolution
        assert result.success is False

    @pytest.mark.asyncio
    async def test_read_absolute_path_rejected(self, temp_workspace):
        tool = ReadFileTool(workspace=str(temp_workspace))
        result = await tool.execute("/etc/passwd")
        assert result.success is False


class TestListDirTool:
    @pytest.mark.asyncio
    async def test_list_root(self, temp_workspace):
        tool = ListDirTool(workspace=str(temp_workspace))
        result = await tool.execute(".")
        assert result.success is True
        entries = result.data["entries"]
        names = [e["name"] for e in entries]
        assert "hello.txt" in names
        assert "sub" in names
        assert ".gitignore" in names

    @pytest.mark.asyncio
    async def test_list_subdirectory(self, temp_workspace):
        tool = ListDirTool(workspace=str(temp_workspace))
        result = await tool.execute("sub")
        assert result.success is True
        names = [e["name"] for e in result.data["entries"]]
        assert "nested.txt" in names

    @pytest.mark.asyncio
    async def test_list_nonexistent(self, temp_workspace):
        tool = ListDirTool(workspace=str(temp_workspace))
        result = await tool.execute("nonexistent")
        assert result.success is False

    @pytest.mark.asyncio
    async def test_list_file_not_dir(self, temp_workspace):
        tool = ListDirTool(workspace=str(temp_workspace))
        result = await tool.execute("hello.txt")
        assert result.success is False
        assert "Not a directory" in result.error

    @pytest.mark.asyncio
    async def test_entry_types(self, temp_workspace):
        tool = ListDirTool(workspace=str(temp_workspace))
        result = await tool.execute(".")
        for e in result.data["entries"]:
            if e["name"] == "sub":
                assert e["type"] == "dir"
            elif e["name"] == "hello.txt":
                assert e["type"] == "file"


class TestSearchContentTool:
    @pytest.mark.asyncio
    async def test_search_find_match(self, temp_workspace):
        tool = SearchContentTool(workspace=str(temp_workspace))
        result = await tool.execute("Hello", path=".")
        assert result.success is True
        assert result.data["count"] >= 1
        assert any("hello.txt" in m["file"] for m in result.data["matches"])

    @pytest.mark.asyncio
    async def test_search_no_match(self, temp_workspace):
        tool = SearchContentTool(workspace=str(temp_workspace))
        result = await tool.execute("NonexistentPatternXYZ", path=".")
        assert result.success is True
        assert result.data["count"] == 0

    @pytest.mark.asyncio
    async def test_search_invalid_regex(self, temp_workspace):
        tool = SearchContentTool(workspace=str(temp_workspace))
        result = await tool.execute("[invalid", path=".")
        assert result.success is False
        assert "Invalid regex" in result.error

    @pytest.mark.asyncio
    async def test_search_with_file_glob(self, temp_workspace):
        tool = SearchContentTool(workspace=str(temp_workspace))
        result = await tool.execute("Hello", path=".", include="*.txt")
        assert result.success is True
        for m in result.data["matches"]:
            assert m["file"].endswith(".txt")

    @pytest.mark.asyncio
    async def test_search_max_results(self, temp_workspace):
        # Create many files with matchable content
        for i in range(10):
            (temp_workspace / f"match_{i}.txt").write_text("TargetPattern\n")
        tool = SearchContentTool(workspace=str(temp_workspace))
        result = await tool.execute("TargetPattern", path=".", max_results=3)
        assert result.data["count"] <= 3
        assert result.data["truncated"] is True
