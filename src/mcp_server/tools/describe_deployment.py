"""
MCP Tool : describe_deployment
Lit la specification complete d un deployment Kubernetes.
Expose les probes, env vars, resource limits et image.
Scope requis : READ
"""

import logging
from kubernetes import client
from kubernetes.client.rest import ApiException

from src.mcp_server.security.auth import verify_token
from src.mcp_server.security.sandbox import validate_request, SandboxViolation
from src.mcp_server.security.audit_log import log_tool_call, log_security_violation

logger = logging.getLogger(__name__)

TOOL_NAME = "describe_deployment"


def run(deployment_name: str, namespace: str, token: str) -> dict:
    """
    Retourne la specification complete d un deployment Kubernetes.
    Inclut : image, replicas, probes, env vars, resource limits,
    strategy, conditions et events recents.

    Args:
        deployment_name : nom du deployment (ex: web-app)
        namespace       : namespace Kubernetes cible
        token           : token d authentification

    Returns:
        dict avec spec complete et analyse automatique des probes
    """
    token_id = token[:8] + "..."

    # 1. Validation sandbox
    try:
        validate_request(TOOL_NAME, namespace, deployment_name)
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
        apps_v1 = client.AppsV1Api()
        deploy = apps_v1.read_namespaced_deployment(
            name=deployment_name,
            namespace=namespace,
        )

        containers = []
        warnings = []

        for container in deploy.spec.template.spec.containers:

            # Probes
            liveness  = None
            readiness = None

            if container.liveness_probe:
                liveness = _parse_probe(container.liveness_probe)
                # Analyse : initialDelaySeconds trop court ?
                delay = container.liveness_probe.initial_delay_seconds or 0
                if delay < 5:
                    warnings.append(
                        "PROBE WARNING: liveness initialDelaySeconds=" +
                        str(delay) + " sur '" + container.name +
                        "' est tres court - peut killer le container avant demarrage"
                    )

            if container.readiness_probe:
                readiness = _parse_probe(container.readiness_probe)
                delay = container.readiness_probe.initial_delay_seconds or 0
                if delay < 3:
                    warnings.append(
                        "PROBE WARNING: readiness initialDelaySeconds=" +
                        str(delay) + " sur '" + container.name +
                        "' est tres court"
                    )

            # Env vars
            env_vars = []
            if container.env:
                for e in container.env:
                    if e.value_from:
                        env_vars.append({
                            "name": e.name,
                            "source": "secretKeyRef" if e.value_from.secret_key_ref
                                      else "configMapKeyRef",
                            "value": "[MASKED]",
                        })
                    else:
                        env_vars.append({
                            "name": e.name,
                            "value": e.value or "",
                        })

            # Resource limits
            resources = {}
            if container.resources:
                resources = {
                    "requests": {
                        "cpu":    str(container.resources.requests.get("cpu", "N/A"))
                                  if container.resources.requests else "N/A",
                        "memory": str(container.resources.requests.get("memory", "N/A"))
                                  if container.resources.requests else "N/A",
                    },
                    "limits": {
                        "cpu":    str(container.resources.limits.get("cpu", "N/A"))
                                  if container.resources.limits else "N/A",
                        "memory": str(container.resources.limits.get("memory", "N/A"))
                                  if container.resources.limits else "N/A",
                    },
                }

            containers.append({
                "name":            container.name,
                "image":           container.image,
                "command":         container.command or [],
                "args":            container.args or [],
                "env_vars":        env_vars,
                "resources":       resources,
                "liveness_probe":  liveness,
                "readiness_probe": readiness,
            })

        # Conditions du deployment
        conditions = []
        if deploy.status and deploy.status.conditions:
            for c in deploy.status.conditions:
                conditions.append({
                    "type":    c.type,
                    "status":  c.status,
                    "reason":  c.reason or "",
                    "message": c.message or "",
                })

        # Analyse automatique de la commande
        for c in containers:
            cmd = " ".join(c.get("command", []) + c.get("args", []))
            if "exit 1" in cmd:
                warnings.append(
                    "CRITICAL: container '" + c["name"] +
                    "' a une commande avec 'exit 1' - crash intentionnel detecte : " + cmd
                )
            if "sleep" in cmd and "exit" in cmd:
                warnings.append(
                    "INFO: container '" + c["name"] +
                    "' utilise sleep + exit - pattern de crash de demo detecte"
                )

        result = {
            "deployment": deployment_name,
            "namespace":  namespace,
            "replicas": {
                "desired":   deploy.spec.replicas,
                "ready":     deploy.status.ready_replicas or 0,
                "available": deploy.status.available_replicas or 0,
            },
            "strategy":   deploy.spec.strategy.type if deploy.spec.strategy else "RollingUpdate",
            "containers": containers,
            "conditions": conditions,
            "warnings":   warnings,
            "diagnosis": (
                "PROBE_ISSUE" if any("PROBE" in w for w in warnings)
                else "INTENTIONAL_CRASH" if any("exit 1" in w for w in warnings)
                else "UNKNOWN - verifier env vars et secrets manquants"
            ),
        }

        log_tool_call(TOOL_NAME, namespace, deployment_name, token_id,
                      True, "deployment spec lue - " + str(len(warnings)) + " warnings")
        return result

    except ApiException as e:
        if e.status == 404:
            return {
                "error": "NOT_FOUND",
                "detail": "Deployment '" + deployment_name + "' introuvable dans '" + namespace + "'",
            }
        log_tool_call(TOOL_NAME, namespace, deployment_name, token_id,
                      False, "", str(e))
        return {"error": "K8S_ERROR", "detail": str(e.reason)}


def _parse_probe(probe) -> dict:
    """Parse un objet probe Kubernetes en dict lisible."""
    result = {
        "initial_delay_seconds": probe.initial_delay_seconds or 0,
        "period_seconds":        probe.period_seconds or 10,
        "timeout_seconds":       probe.timeout_seconds or 1,
        "failure_threshold":     probe.failure_threshold or 3,
        "success_threshold":     probe.success_threshold or 1,
    }
    if probe.exec:
        result["type"]    = "exec"
        result["command"] = probe.exec.command
    elif probe.http_get:
        result["type"] = "httpGet"
        result["path"] = probe.http_get.path
        result["port"] = str(probe.http_get.port)
    elif probe.tcp_socket:
        result["type"] = "tcpSocket"
        result["port"] = str(probe.tcp_socket.port)
    return result
