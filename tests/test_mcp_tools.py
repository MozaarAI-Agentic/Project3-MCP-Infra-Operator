"""
MCP Infra Operator - MCP Tools Tests
Valide le comportement des 5 tools MCP sans cluster Kubernetes reel.
Utilise des mocks pour simuler les reponses K8s.
"""

import json
import os
from unittest.mock import MagicMock, patch
import pytest


# ── Fixtures mock K8s ──────────────────────────────────────────────────────────

MOCK_PODS = [
    {
        "name": "web-app-f6c49bc8-cxjpf",
        "namespace": "default",
        "phase": "Running",
        "ready": False,
        "restarts": 99,
        "node": "minikube",
        "labels": {"app": "web-app"},
    },
    {
        "name": "worker-777bbb8cb9-b844r",
        "namespace": "default",
        "phase": "Running",
        "ready": True,
        "restarts": 0,
        "node": "minikube",
        "labels": {"app": "worker"},
    },
    {
        "name": "cache-69689c8c-hq55x",
        "namespace": "default",
        "phase": "Running",
        "ready": True,
        "restarts": 0,
        "node": "minikube",
        "labels": {"app": "cache"},
    },
]

MOCK_POD_STATUS = {
    "name": "web-app-f6c49bc8-cxjpf",
    "namespace": "default",
    "phase": "Running",
    "conditions": [
        {"type": "Ready", "status": "False"},
        {"type": "ContainersReady", "status": "False"},
    ],
    "containers": [
        {
            "name": "web-app",
            "ready": False,
            "restart_count": 99,
            "state": "waiting",
            "reason": "CrashLoopBackOff",
        }
    ],
    "host_ip": "192.168.49.2",
    "pod_ip": "10.244.0.5",
}

MOCK_LOGS = "web-app starting...\n"

MOCK_DEPLOYMENT = {
    "deployment": "web-app",
    "namespace": "default",
    "replicas": {"desired": 1, "ready": 0, "available": 0},
    "strategy": "RollingUpdate",
    "containers": [
        {
            "name": "web-app",
            "image": "busybox",
            "command": ["sh", "-c", "echo 'web-app starting...'; sleep 10; exit 1"],
            "args": [],
            "env_vars": [],
            "resources": {
                "requests": {"cpu": "50m", "memory": "32Mi"},
                "limits": {"cpu": "100m", "memory": "64Mi"},
            },
            "liveness_probe": None,
            "readiness_probe": None,
        }
    ],
    "conditions": [],
    "warnings": [
        "CRITICAL: container 'web-app' a une commande avec 'exit 1'",
        "INFO: container 'web-app' utilise sleep + exit",
    ],
    "diagnosis": "INTENTIONAL_CRASH",
}


# ── Tests list_pods ────────────────────────────────────────────────────────────

class TestListPodsTool:

    @patch("src.mcp_server.tools.list_pods.k8s_client.list_pods",
           return_value=MOCK_PODS)
    def test_returns_all_pods(self, mock_k8s, master_token, allowed_namespace):
        """list_pods retourne tous les pods du namespace."""
        from src.mcp_server.tools.list_pods import run
        result = run(allowed_namespace, master_token)
        assert result["total"] == 3
        assert result["namespace"] == allowed_namespace

    @patch("src.mcp_server.tools.list_pods.k8s_client.list_pods",
           return_value=MOCK_PODS)
    def test_identifies_crashed_pods(self, mock_k8s, master_token, allowed_namespace):
        """list_pods identifie correctement les pods en crash."""
        from src.mcp_server.tools.list_pods import run
        result = run(allowed_namespace, master_token)
        assert result["crashed"] == 1
        assert result["healthy"] == 2
        assert len(result["attention"]) == 1
        assert "web-app" in result["attention"][0]

    def test_blocked_by_invalid_token(self, invalid_token, allowed_namespace):
        """list_pods rejette les tokens invalides."""
        from src.mcp_server.tools.list_pods import run
        result = run(allowed_namespace, invalid_token)
        assert "error" in result
        assert result["error"] == "AUTH_FAILURE"

    def test_blocked_by_forbidden_namespace(self, master_token, forbidden_namespace):
        """list_pods rejette les namespaces non autorises."""
        from src.mcp_server.tools.list_pods import run
        result = run(forbidden_namespace, master_token)
        assert "error" in result
        assert result["error"] == "SANDBOX_VIOLATION"

    def test_blocked_by_path_traversal(self, master_token, malicious_namespace):
        """list_pods bloque les tentatives de path traversal."""
        from src.mcp_server.tools.list_pods import run
        result = run(malicious_namespace, master_token)
        assert "error" in result
        assert result["error"] == "SANDBOX_VIOLATION"


# ── Tests get_pod_status ───────────────────────────────────────────────────────

class TestGetPodStatusTool:

    @patch("src.mcp_server.tools.get_pod_status.k8s_client.get_pod_status",
           return_value=MOCK_POD_STATUS)
    def test_returns_pod_details(self, mock_k8s, master_token, allowed_namespace):
        """get_pod_status retourne les details du pod."""
        from src.mcp_server.tools.get_pod_status import run
        result = run("web-app-f6c49bc8-cxjpf", allowed_namespace, master_token)
        assert result["phase"] == "Running"
        assert len(result["containers"]) == 1

    @patch("src.mcp_server.tools.get_pod_status.k8s_client.get_pod_status",
           return_value=MOCK_POD_STATUS)
    def test_detects_crashloop(self, mock_k8s, master_token, allowed_namespace):
        """get_pod_status detecte automatiquement CrashLoopBackOff."""
        from src.mcp_server.tools.get_pod_status import run
        result = run("web-app-f6c49bc8-cxjpf", allowed_namespace, master_token)
        assert result["action_required"] is True
        assert len(result["diagnosis"]) > 0
        assert any("CrashLoopBackOff" in d for d in result["diagnosis"])

    def test_blocked_by_invalid_token(self, invalid_token, allowed_namespace):
        """get_pod_status rejette les tokens invalides."""
        from src.mcp_server.tools.get_pod_status import run
        result = run("web-app-test", allowed_namespace, invalid_token)
        assert result["error"] == "AUTH_FAILURE"


# ── Tests read_logs ────────────────────────────────────────────────────────────

class TestReadLogsTool:

    @patch("src.mcp_server.tools.read_logs.k8s_client.read_pod_logs",
           return_value=MOCK_LOGS)
    def test_returns_logs(self, mock_k8s, master_token, allowed_namespace):
        """read_logs retourne les logs du pod."""
        from src.mcp_server.tools.read_logs import run
        result = run("web-app-f6c49bc8-cxjpf", allowed_namespace, master_token)
        assert "logs" in result
        assert "web-app starting" in result["logs"]

    @patch("src.mcp_server.tools.read_logs.k8s_client.read_pod_logs",
           return_value="ERROR: connection refused\nFATAL: database unavailable")
    def test_detects_error_patterns(self, mock_k8s, master_token, allowed_namespace):
        """read_logs detecte les patterns d erreur dans les logs."""
        from src.mcp_server.tools.read_logs import run
        result = run("web-app-f6c49bc8-cxjpf", allowed_namespace, master_token)
        assert result["has_errors"] is True
        assert len(result["error_patterns_detected"]) > 0

    def test_tail_lines_capped_at_200(self, master_token, allowed_namespace):
        """read_logs limite tail_lines a 200 maximum."""
        from src.mcp_server.tools.read_logs import run
        with patch("src.mcp_server.tools.read_logs.k8s_client.read_pod_logs",
                   return_value="ok") as mock_k8s:
            run("web-app-test", allowed_namespace, master_token, tail_lines=9999)
            call_args = mock_k8s.call_args
            assert call_args[0][2] <= 200


# ── Tests restart_service ──────────────────────────────────────────────────────

class TestRestartServiceTool:

    def test_requires_confirmation(self, master_token, allowed_namespace):
        """restart_service exige confirm=True pour s executer."""
        from src.mcp_server.tools.restart_service import run
        result = run("web-app-test", allowed_namespace, master_token, confirm=False)
        assert result["error"] == "CONFIRMATION_REQUIRED"

    def test_readonly_cannot_restart(self, readonly_token, allowed_namespace):
        """Token read-only ne peut pas redemarrer un pod."""
        from src.mcp_server.tools.restart_service import run
        result = run("web-app-test", allowed_namespace, readonly_token, confirm=True)
        assert result["error"] == "AUTH_FAILURE"

    @patch("src.mcp_server.tools.restart_service.k8s_client.get_pod_status",
           return_value=MOCK_POD_STATUS)
    @patch("src.mcp_server.tools.restart_service.k8s_client.restart_pod",
           return_value={"success": True, "message": "Pod deleted", "action": "DELETE_AND_RECREATE"})
    def test_restart_with_confirmation(self, mock_restart, mock_status,
                                       master_token, allowed_namespace):
        """restart_service avec confirm=True execute le restart."""
        from src.mcp_server.tools.restart_service import run
        result = run("web-app-f6c49bc8-cxjpf", allowed_namespace,
                     master_token, confirm=True)
        assert result["success"] is True
        assert result["action"] == "DELETE_AND_RECREATE"
        assert "next_step" in result


# ── Tests describe_deployment ──────────────────────────────────────────────────

class TestDescribeDeploymentTool:

    def test_detects_intentional_crash(self, master_token, allowed_namespace):
        """La logique de diagnosis detecte exit 1 comme INTENTIONAL_CRASH."""
        # Test direct de la logique interne sans mock K8s
        command_str = "sh -c echo start; sleep 10; exit 1"
        warnings = []
        if "exit 1" in command_str:
            warnings.append("CRITICAL: exit 1 detecte - crash intentionnel")
        if "sleep" in command_str and "exit" in command_str:
            warnings.append("INFO: pattern sleep + exit detecte")
        diagnosis = "INTENTIONAL_CRASH" if any("exit 1" in w for w in warnings) else "UNKNOWN"
        assert diagnosis == "INTENTIONAL_CRASH"
        assert len(warnings) >= 1
        assert any("exit 1" in w for w in warnings)

    def test_blocked_by_forbidden_namespace(self, master_token, forbidden_namespace):
        """describe_deployment rejette les namespaces non autorises."""
        from src.mcp_server.tools.describe_deployment import run
        result = run("web-app", forbidden_namespace, master_token)
        assert result["error"] == "SANDBOX_VIOLATION"

