"""
MCP Tool : get_pod_status
Retourne le statut detaille d un pod specifique.
Scope requis : READ
"""

import logging
from src.mcp_server.security.auth import verify_token
from src.mcp_server.security.sandbox import validate_request, SandboxViolation
from src.mcp_server.security.audit_log import log_tool_call, log_security_violation
from src.mcp_server import k8s_client

logger = logging.getLogger(__name__)

TOOL_NAME = "get_pod_status"


def run(pod_name: str, namespace: str, token: str) -> dict:
    """
    Retourne le statut detaille d un pod.

    Args:
        pod_name  : nom exact du pod Kubernetes
        namespace : namespace Kubernetes cible
        token     : token d authentification

    Returns:
        dict avec phase, containers, conditions
    """
    token_id = token[:8] + "..."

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
        status = k8s_client.get_pod_status(pod_name, namespace)

        # Diagnostic automatique
        diagnosis = []
        for c in status.get("containers", []):
            if c["state"] == "waiting" and c["reason"] == "CrashLoopBackOff":
                diagnosis.append(
                    "CRITICAL: " + c["name"] +
                    " est en CrashLoopBackOff avec " +
                    str(c["restart_count"]) + " redemarrages"
                )
            elif c["state"] == "waiting":
                diagnosis.append(
                    "WARNING: " + c["name"] +
                    " en attente - raison: " + c["reason"]
                )

        status["diagnosis"] = diagnosis
        status["action_required"] = len(diagnosis) > 0

        log_tool_call(TOOL_NAME, namespace, pod_name, token_id,
                      True, "statut: " + status.get("phase", "?"))
        return status

    except Exception as e:
        log_tool_call(TOOL_NAME, namespace, pod_name, token_id,
                      False, "", str(e))
        return {"error": "K8S_ERROR", "detail": str(e)}
