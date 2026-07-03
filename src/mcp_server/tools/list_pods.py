"""
MCP Tool : list_pods
Liste tous les pods d un namespace avec leur statut.
Scope requis : READ
"""

import logging
from src.mcp_server.security.auth import verify_token
from src.mcp_server.security.sandbox import validate_request, SandboxViolation
from src.mcp_server.security.audit_log import log_tool_call, log_security_violation
from src.mcp_server import k8s_client

logger = logging.getLogger(__name__)

TOOL_NAME = "list_pods"


def run(namespace: str, token: str) -> dict:
    """
    Liste tous les pods d un namespace.

    Args:
        namespace : namespace Kubernetes cible
        token     : token d authentification

    Returns:
        dict avec pods (liste) et summary
    """
    token_id = token[:8] + "..."

    # 1. Validation sandbox
    try:
        validate_request(TOOL_NAME, namespace)
    except SandboxViolation as e:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "SANDBOX_VIOLATION", str(e))
        return {"error": "SANDBOX_VIOLATION", "detail": str(e)}

    # 2. Verification token
    ok, reason, claims = verify_token(token, TOOL_NAME, namespace)
    if not ok:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "AUTH_FAILURE", reason)
        return {"error": "AUTH_FAILURE", "detail": reason}

    # 3. Execution
    try:
        pods = k8s_client.list_pods(namespace)
        crashed = [p for p in pods if p["restarts"] > 0]
        healthy = [p for p in pods if p["restarts"] == 0]

        result = {
            "namespace": namespace,
            "total": len(pods),
            "healthy": len(healthy),
            "crashed": len(crashed),
            "pods": pods,
            "attention": (
                [p["name"] + " (" + str(p["restarts"]) + " restarts)"
                 for p in crashed]
                if crashed else []
            ),
        }
        log_tool_call(TOOL_NAME, namespace, "", token_id,
                      True, str(len(pods)) + " pods listes")
        return result

    except Exception as e:
        log_tool_call(TOOL_NAME, namespace, "", token_id,
                      False, "", str(e))
        return {"error": "K8S_ERROR", "detail": str(e)}
