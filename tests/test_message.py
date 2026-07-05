"""Tests for core/message.py — Message protocol."""
import pytest
from src.core.message import Message, Role


class TestRole:
    def test_role_values(self):
        assert Role.SYSTEM.value == "system"
        assert Role.USER.value == "user"
        assert Role.ASSISTANT.value == "assistant"
        assert Role.TOOL.value == "tool"

    def test_role_from_string(self):
        assert Role("user") == Role.USER
        assert Role("system") == Role.SYSTEM
        with pytest.raises(ValueError):
            Role("invalid")


class TestMessage:
    def test_user_message(self):
        msg = Message.user("Hello")
        assert msg.role == Role.USER
        assert msg.content == "Hello"

    def test_system_message(self):
        msg = Message.system("You are a bot")
        assert msg.role == Role.SYSTEM
        assert msg.content == "You are a bot"

    def test_assistant_message(self):
        msg = Message.assistant("Hi there")
        assert msg.role == Role.ASSISTANT
        assert msg.content == "Hi there"

    def test_assistant_with_tool_calls(self):
        msg = Message.assistant("", tool_calls=[{"id": "1", "type": "function", "function": {"name": "test", "arguments": "{}"}}])  # noqa: E501
        assert msg.tool_calls is not None
        assert len(msg.tool_calls) == 1

    def test_to_dict_basic(self):
        msg = Message.user("Hello")
        d = msg.to_dict()
        assert d == {"role": "user", "content": "Hello"}

    def test_to_dict_with_tool_calls(self):
        msg = Message(role=Role.ASSISTANT, content="", tool_calls=[{"id": "1", "type": "function", "function": {"name": "f", "arguments": {}}}])  # noqa: E501
        d = msg.to_dict()
        assert d["role"] == "assistant"
        assert "tool_calls" in d

    def test_to_dict_with_tool_call_id(self):
        msg = Message(role=Role.TOOL, content="result", tool_call_id="abc123")
        d = msg.to_dict()
        assert d["tool_call_id"] == "abc123"

    def test_to_dict_with_name(self):
        msg = Message(role=Role.USER, content="hi", name="jarry")
        d = msg.to_dict()
        assert d["name"] == "jarry"

    def test_to_dict_excludes_none_fields(self):
        msg = Message.user("test")
        d = msg.to_dict()
        assert "reasoning_content" not in d
        assert "tool_call_id" not in d
        assert "tool_calls" not in d
        assert "name" not in d
