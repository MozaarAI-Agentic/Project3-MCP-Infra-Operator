"""
MCP Tool : restart_service
Redémarre un pod Kubernetes en le supprimant.
Kubernetes le recrée automatiquement via le ReplicaSet.
Scope requis : WRITE - le seul tool destructif du systeme.
"""

import logging
import time
from src.mcp_server.security.auth import verify_token
from src.mcp_server.security.sandbox import validate_request, SandboxViolation
from src.mcp_server.security.audit_log import log_tool_call, log_security_violation
from src.mcp_server import k8s_client

logger = logging.getLogger(__name__)

TOOL_NAME = "restart_service"


def run(pod_name: str, namespace: str, token: str,
        confirm: bool = False) -> dict:
    """
    Redémarre un pod en le supprimant.
    Kubernetes le recrée automatiquement via le ReplicaSet.

    Args:
        pod_name  : nom exact du pod a redemarrer
        namespace : namespace Kubernetes cible
        token     : token d authentification (scope WRITE requis)
        confirm   : doit etre True pour executer (securite supplementaire)

    Returns:
        dict avec success, message, action
    """
    token_id = token[:8] + "..."

    # Garde-fou supplementaire : confirmation explicite requise
    if not confirm:
        return {
            "error": "CONFIRMATION_REQUIRED",
            "detail": (
                "restart_service est une action destructive. "
                "Relancez avec confirm=True pour confirmer le redemarrage."
            ),
            "pod": pod_name,
            "namespace": namespace,
        }

    try:
        validate_request(TOOL_NAME, namespace, pod_name)
    except SandboxViolation as e:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "SANDBOX_VIOLATION", str(e))
        return {"error": "SANDBOX_VIOLATION", "detail": str(e)}

    # Verification token - scope WRITE obligatoire
    ok, reason, claims = verify_token(token, TOOL_NAME, namespace)
    if not ok:
        log_security_violation(TOOL_NAME, namespace, token_id,
                               "AUTH_FAILURE", reason)
        return {"error": "AUTH_FAILURE", "detail": reason}

    try:
        # Snapshot du statut avant action
        before = k8s_client.get_pod_status(pod_name, namespace)
        restarts_before = sum(
            c["restart_count"] for c in before.get("containers", [])
        )

        # Execution du restart
        result = k8s_client.restart_pod(pod_name, namespace)

        log_tool_call(
            TOOL_NAME, namespace, pod_name, token_id,
            result["success"],
            "restarts_avant=" + str(restarts_before) +
            " | action=" + result.get("action", ""),
        )

        return {
            "success": result["success"],
            "pod": pod_name,
            "namespace": namespace,
            "message": result["message"],
            "restarts_before": restarts_before,
            "action": result.get("action", ""),
            "next_step": (
                "Attendre 15-30 secondes puis appeler "
                "get_pod_status pour verifier la recuperation."
            ) if result["success"] else "Verifier les droits et l etat du cluster.",
        }

    except Exception as e:
        log_tool_call(TOOL_NAME, namespace, pod_name, token_id,
                      False, "", str(e))
        return {"error": "K8S_ERROR", "detail": str(e)}
