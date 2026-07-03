"""
MCP Infra Operator - Security Layer Tests
Valide les 3 couches de securite :
  1. Token-scoped authentication
  2. Namespace sandbox (path traversal protection)
  3. Audit log (append-only)
"""

import json
import os
import pytest

from src.mcp_server.security.auth import (
    verify_token,
    TOOL_SCOPE_MAP,
    SCOPE_READ,
    SCOPE_WRITE,
    SCOPE_ADMIN,
)
from src.mcp_server.security.sandbox import (
    validate_namespace,
    validate_pod_name,
    validate_request,
    SandboxViolation,
)
from src.mcp_server.security.audit_log import (
    log_tool_call,
    log_security_violation,
    get_recent_logs,
)


# ── LAYER 1 : Token-Scoped Authentication ─────────────────────────────────────

class TestTokenAuth:

    def test_master_token_can_read(self, master_token, allowed_namespace):
        """Token admin peut appeler les tools READ."""
        ok, reason, claims = verify_token(master_token, "list_pods", allowed_namespace)
        assert ok is True
        assert reason == "OK"
        assert claims is not None

    def test_master_token_can_write(self, master_token, allowed_namespace):
        """Token admin peut appeler les tools WRITE (restart_service)."""
        ok, reason, claims = verify_token(master_token, "restart_service", allowed_namespace)
        assert ok is True
        assert claims.scope == SCOPE_ADMIN

    def test_readonly_token_can_read(self, readonly_token, allowed_namespace):
        """Token read-only peut appeler list_pods."""
        ok, reason, _ = verify_token(readonly_token, "list_pods", allowed_namespace)
        assert ok is True

    def test_readonly_token_cannot_restart(self, readonly_token, allowed_namespace):
        """Token read-only NE PEUT PAS appeler restart_service."""
        ok, reason, _ = verify_token(readonly_token, "restart_service", allowed_namespace)
        assert ok is False
        assert "Scope insuffisant" in reason or "insuffisant" in reason.lower()

    def test_invalid_token_rejected(self, invalid_token, allowed_namespace):
        """Token invalide est rejete."""
        ok, reason, claims = verify_token(invalid_token, "list_pods", allowed_namespace)
        assert ok is False
        assert claims is None

    def test_token_forbidden_namespace(self, master_token):
        """Token valide mais namespace hors perimetre est rejete."""
        truly_forbidden = "production-secret"
        ok, reason, _ = verify_token(master_token, "list_pods", truly_forbidden)
        assert ok is False
        assert "production-secret" in reason or "autorise" in reason.lower()

    def test_all_read_tools_in_scope_map(self):
        """Tous les tools READ sont dans le mapping de scope."""
        read_tools = ["list_pods", "get_pod_status", "read_logs", "describe_deployment"]
        for tool in read_tools:
            assert tool in TOOL_SCOPE_MAP
            assert TOOL_SCOPE_MAP[tool] == SCOPE_READ

    def test_restart_service_requires_write(self):
        """restart_service requiert scope WRITE."""
        assert TOOL_SCOPE_MAP.get("restart_service") == SCOPE_WRITE


# ── LAYER 2 : Namespace Sandbox ───────────────────────────────────────────────

class TestNamespaceSandbox:

    def test_valid_namespace_accepted(self, allowed_namespace):
        """Namespace valide et autorise passe sans exception."""
        validate_namespace(allowed_namespace)  # Ne doit pas lever d exception

    def test_forbidden_namespace_blocked(self, forbidden_namespace):
        """Namespace hors allowlist est bloque."""
        with pytest.raises(SandboxViolation) as exc:
            validate_namespace(forbidden_namespace)
        assert forbidden_namespace in str(exc.value) or "perimetre" in str(exc.value).lower()

    def test_path_traversal_blocked(self, malicious_namespace):
        """Tentative de path traversal '../kube-system' est bloquee."""
        with pytest.raises(SandboxViolation) as exc:
            validate_namespace(malicious_namespace)
        assert "suspect" in str(exc.value).lower() or "traversal" in str(exc.value).lower() or ".." in str(exc.value)

    def test_empty_namespace_blocked(self):
        """Namespace vide est bloque."""
        with pytest.raises(SandboxViolation):
            validate_namespace("")

    def test_namespace_with_semicolon_blocked(self):
        """Injection via point-virgule est bloquee."""
        with pytest.raises(SandboxViolation):
            validate_namespace("default;rm -rf /")

    def test_namespace_with_slash_blocked(self):
        """Slash dans le namespace est bloque."""
        with pytest.raises(SandboxViolation):
            validate_namespace("default/secret")

    def test_namespace_with_pipe_blocked(self):
        """Pipe dans le namespace est bloque."""
        with pytest.raises(SandboxViolation):
            validate_namespace("default|cat /etc/passwd")

    def test_valid_pod_name_accepted(self):
        """Nom de pod valide passe sans exception."""
        validate_pod_name("web-app-f6c49bc8-cxjpf")

    def test_pod_name_with_injection_blocked(self):
        """Injection dans le nom de pod est bloquee."""
        with pytest.raises(SandboxViolation):
            validate_pod_name("web-app; kubectl delete all")

    def test_validate_request_combines_checks(self, allowed_namespace):
        """validate_request combine namespace + pod en un seul appel."""
        validate_request("list_pods", allowed_namespace, "web-app-123")

    def test_validate_request_blocks_bad_namespace(self, forbidden_namespace):
        """validate_request bloque les namespaces non autorises."""
        with pytest.raises(SandboxViolation):
            validate_request("list_pods", forbidden_namespace, "web-app")


# ── LAYER 3 : Audit Log ───────────────────────────────────────────────────────

class TestAuditLog:

    def test_tool_call_logged(self):
        """Un appel de tool est enregistre dans le log."""
        entry = log_tool_call(
            tool_name="test_tool",
            namespace="default",
            pod_name="test-pod",
            token_id="tok_test01",
            success=True,
            result_summary="test entry",
        )
        assert entry["tool"] == "test_tool"
        assert entry["success"] is True
        assert entry["namespace"] == "default"
        assert "timestamp" in entry

    def test_security_violation_logged(self):
        """Une violation de securite est enregistree avec level CRITICAL."""
        entry = log_security_violation(
            tool_name="restart_service",
            namespace="kube-system",
            token_id="tok_bad001",
            violation_type="SANDBOX_VIOLATION",
            details="Namespace hors perimetre",
        )
        assert entry["level"] == "CRITICAL"
        assert entry["event"] == "SECURITY_VIOLATION"
        assert entry["violation_type"] == "SANDBOX_VIOLATION"

    def test_logs_are_retrievable(self):
        """Les logs recents sont recuperables."""
        log_tool_call("list_pods", "default", "", "tok_test02",
                      True, "test retrieve")
        logs = get_recent_logs(5)
        assert isinstance(logs, list)
        assert len(logs) > 0
        assert "tool" in logs[-1]
        assert "timestamp" in logs[-1]

    def test_log_is_append_only(self):
        """Verifie que le log est append-only (chaque entree est independante)."""
        log_tool_call("tool_a", "default", "pod-1", "tok_a", True, "entry A")
        log_tool_call("tool_b", "default", "pod-2", "tok_b", True, "entry B")

        logs = get_recent_logs(10)
        tools_in_log = [e["tool"] for e in logs]
        assert "tool_a" in tools_in_log
        assert "tool_b" in tools_in_log

    def test_failed_call_logged_with_error(self):
        """Un appel echoue est enregistre avec le message d erreur."""
        entry = log_tool_call(
            tool_name="restart_service",
            namespace="default",
            pod_name="crashed-pod",
            token_id="tok_fail01",
            success=False,
            result_summary="",
            error="K8S_ERROR: connection refused",
        )
        assert entry["success"] is False
        assert entry["error"] == "K8S_ERROR: connection refused"

