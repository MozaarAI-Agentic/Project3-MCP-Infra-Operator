"""
MCP Tool : read_logs
Lit les logs d un pod Kubernetes.
Scope requis : READ
"""

import logging
from src.mcp_server.security.auth import verify_token
from src.mcp_server.security.sandbox import validate_request, SandboxViolation
from src.mcp_server.security.audit_log import log_tool_call, log_security_violation
from src.mcp_server import k8s_client

logger = logging.getLogger(__name__)

TOOL_NAME = "read_logs"


def run(pod_name: str, namespace: str, token: str,
        tail_lines: int = 50) -> dict:
    """
    Lit les logs d un pod.

    Args:
        pod_name   : nom exact du pod Kubernetes
        namespace  : namespace Kubernetes cible
        token      : token d authentification
        tail_lines : nombre de lignes a retourner (defaut 50)

    Returns:
        dict avec logs (str) et metadata
    """
    token_id = token[:8] + "..."

    # Limite la taille pour eviter les abus
    tail_lines = min(tail_lines, 200)

    try:
        validate_request(TOOL_NAME, namespace, pod_name)
    except SandboxViolation as e:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "SANDBOX_VIOLATION", str(e))
        return {"error": "SANDBOX_VIOLATION", "detail": str(e)}

    ok, reason, claims = verify_token(token, TOOL_NAME, namespace)
    if not ok:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "AUTH_FAILURE", reason)
        return {"error": "AUTH_FAILURE", "detail": reason}

    try:
        logs = k8s_client.read_pod_logs(pod_name, namespace, tail_lines)

        # Detection automatique de patterns d erreur dans les logs
        error_patterns = ["error", "exception", "fatal",
                          "panic", "killed", "oom", "exit"]
        detected = []
        for line in logs.lower().split("\n"):
            for pattern in error_patterns:
                if pattern in line and line not in detected:
                    detected.append(line.strip()[:100])
                    break

        result = {
            "pod": pod_name,
            "namespace": namespace,
            "tail_lines": tail_lines,
            "logs": logs,
            "error_patterns_detected": detected[:5],
            "has_errors": len(detected) > 0,
        }

        log_tool_call(TOOL_NAME, namespace, pod_name, token_id,
                      True, str(len(logs)) + " chars lus")
        return result

    except Exception as e:
        log_tool_call(TOOL_NAME, namespace, pod_name, token_id,
                      False, "", str(e))
        return {"error": "K8S_ERROR", "detail": str(e)}
