"""Tests for governance/gate.py — RBAC, rate limiting, injection scan."""
import time
import pytest
from src.governance.gate import GovernanceGate, GateResult


class TestGateResult:
    def test_allowed_result(self):
        r = GateResult(allowed=True, reason="ok")
        assert r.allowed is True
        assert r.requires_approval is False

    def test_denied_result(self):
        r = GateResult(allowed=False, reason="RBAC_DENY")
        assert r.allowed is False

    def test_to_dict(self):
        r = GateResult(allowed=True, reason="test")
        d = r.to_dict()
        assert d["allowed"] is True
        assert d["reason"] == "test"
        assert d["requires_approval"] is False


class TestGovernanceGateRBAC:
    @pytest.fixture
    def gate(self):
        return GovernanceGate(rate_limit_per_minute=100)

    def test_user_can_call_safe(self, gate):
        result = gate.check("read_file", {"path": "test.txt"}, risk_level="safe", caller_role="user")
        assert result.allowed is True

    def test_user_cannot_call_moderate(self, gate):
        result = gate.check("write_file", {"path": "test.txt"}, risk_level="moderate", caller_role="user")
        assert result.allowed is False
        assert "RBAC_DENY" in result.reason

    def test_user_cannot_call_dangerous(self, gate):
        result = gate.check("exec_shell", {"cmd": "ls"}, risk_level="dangerous", caller_role="user")
        assert result.allowed is False
        assert "RBAC_DENY" in result.reason

    def test_developer_can_call_moderate(self, gate):
        result = gate.check("write_file", {"path": "test.txt"}, risk_level="moderate", caller_role="developer")
        assert result.allowed is True

    def test_developer_cannot_call_dangerous(self, gate):
        result = gate.check("exec_shell", {"cmd": "ls"}, risk_level="dangerous", caller_role="developer")
        assert result.allowed is False

    def test_admin_can_call_dangerous(self, gate):
        result = gate.check("exec_shell", {"cmd": "ls"}, risk_level="dangerous", caller_role="admin")
        assert result.allowed is True
        assert result.requires_approval is True

    def test_unknown_role_defaults_to_user(self, gate):
        result = gate.check("exec_shell", {"cmd": "ls"}, risk_level="dangerous", caller_role="unknown")
        assert result.allowed is False


class TestGovernanceGateRateLimit:
    @pytest.fixture
    def gate(self):
        return GovernanceGate(rate_limit_per_minute=3)

    def test_within_limit(self, gate):
        for i in range(3):
            result = gate.check(f"tool_{i}", {}, risk_level="safe", caller_role="user")
            assert result.allowed is True

    def test_exceeds_limit(self, gate):
        for i in range(3):
            gate.check(f"tool_{i}", {}, risk_level="safe", caller_role="user")
        # 4th call should be blocked
        result = gate.check("tool_4", {}, risk_level="safe", caller_role="user")
        assert result.allowed is False
        assert "RATE_LIMIT" in result.reason

    def test_get_rate_limit_remaining(self, gate):
        assert gate.get_rate_limit_remaining("user") == 3
        gate.check("t1", {}, risk_level="safe", caller_role="user")
        assert gate.get_rate_limit_remaining("user") == 2

    def test_rate_limit_per_role(self, gate):
        # Exhaust user limit
        for i in range(3):
            gate.check(f"t_{i}", {}, risk_level="safe", caller_role="user")
        # Developer should still have quota
        result = gate.check("t_dev", {}, risk_level="safe", caller_role="developer")
        assert result.allowed is True


class TestGovernanceGateInjectionScan:
    @pytest.fixture
    def gate(self):
        return GovernanceGate(rate_limit_per_minute=100, enable_injection_scan=True)

    def test_path_traversal_requires_approval(self, gate):
        result = gate.check("read_file", {"path": "../../etc/passwd"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is True
        assert result.path_traversal is True
        assert "PATH_TRAVERSAL" in result.reason

    def test_path_traversal_windows_requires_approval(self, gate):
        result = gate.check("read_file", {"path": "..\\..\\windows"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is True
        assert result.path_traversal is True
        assert "PATH_TRAVERSAL" in result.reason

    def test_shell_substitution_blocked(self, gate):
        result = gate.check("read_file", {"path": "$(whoami)"}, risk_level="safe", caller_role="user")
        assert result.allowed is False

    def test_shell_rm_blocked(self, gate):
        result = gate.check("search_content", {"pattern": "; rm -rf /"}, risk_level="safe", caller_role="user")
        assert result.allowed is False

    def test_normal_path_allowed(self, gate):
        result = gate.check("read_file", {"path": "README.md"}, risk_level="safe", caller_role="user")
        assert result.allowed is True

    def test_injection_scan_disabled(self):
        gate = GovernanceGate(rate_limit_per_minute=100, enable_injection_scan=False)
        result = gate.check("read_file", {"path": "../../etc/passwd"}, risk_level="safe", caller_role="user")
        assert result.allowed is True

    def test_path_traversal_with_injection_still_blocked(self, gate):
        """When both path traversal AND injection pattern present, injection wins (blocked)."""
        result = gate.check("read_file", {"path": "../../; rm -rf /"}, risk_level="safe", caller_role="user")
        assert result.allowed is False
        assert "INJECTION_DETECTED" in result.reason

    def test_path_traversal_non_path_param_ignored(self, gate):
        """Path traversal in non-path parameters should not trigger approval."""
        result = gate.check("read_file", {"content": "../foo"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is False

    def test_path_traversal_approval_to_dict(self, gate):
        result = gate.check("read_file", {"path": "../outside.txt"}, risk_level="safe", caller_role="user")
        d = result.to_dict()
        assert d["path_traversal"] is True

    def test_absolute_path_windows_requires_approval(self, gate):
        result = gate.check("list_dir", {"path": "D:\\360Downloads\\Test"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is True
        assert result.path_traversal is True
        assert "PATH_TRAVERSAL" in result.reason
        assert "absolute path" in result.reason.lower()

    def test_absolute_path_unix_requires_approval(self, gate):
        result = gate.check("read_file", {"path": "/etc/passwd"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is True
        assert result.path_traversal is True
        assert "PATH_TRAVERSAL" in result.reason

    def test_relative_path_with_slash_not_absolute(self, gate):
        result = gate.check("read_file", {"path": "./subdir/file.txt"}, risk_level="safe", caller_role="user")
        assert result.allowed is True
        assert result.requires_approval is False

    def test_non_string_params_not_scanned(self, gate):
        # Integer params should not trigger injection scan
        result = gate.check("tool", {"count": 123}, risk_level="safe", caller_role="user")
        assert result.allowed is True