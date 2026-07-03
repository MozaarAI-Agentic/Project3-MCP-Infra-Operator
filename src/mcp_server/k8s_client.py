"""
MCP Infra Operator - Kubernetes Client Wrapper
Point d acces unique vers l API Kubernetes.
Isole toute la logique k8s en un seul endroit.
"""

import logging
from typing import Optional

from kubernetes import client, config
from kubernetes.client.rest import ApiException

from src.config import K8S_IN_CLUSTER, KUBECONFIG_PATH

logger = logging.getLogger(__name__)


def _load_k8s_config() -> None:
    """Charge la configuration Kubernetes selon l environnement."""
    if K8S_IN_CLUSTER:
        config.load_incluster_config()
        logger.info("Config Kubernetes : mode in-cluster")
    elif KUBECONFIG_PATH:
        config.load_kube_config(config_file=KUBECONFIG_PATH)
        logger.info("Config Kubernetes : kubeconfig personnalise")
    else:
        config.load_kube_config()
        logger.info("Config Kubernetes : kubeconfig local (~/.kube/config)")


# Charge la config au import du module
_load_k8s_config()

# Clients Kubernetes
_core_v1    = client.CoreV1Api()
_apps_v1    = client.AppsV1Api()


def list_pods(namespace: str) -> list[dict]:
    """
    Liste tous les pods d un namespace avec leur statut.
    Retourne une liste de dicts avec name, status, restarts, ready.
    """
    try:
        pods = _core_v1.list_namespaced_pod(namespace=namespace)
        result = []
        for pod in pods.items:
            container_statuses = pod.status.container_statuses or []
            restarts = sum(
                cs.restart_count for cs in container_statuses
            ) if container_statuses else 0
            ready = all(
                cs.ready for cs in container_statuses
            ) if container_statuses else False

            result.append({
                "name": pod.metadata.name,
                "namespace": pod.metadata.namespace,
                "phase": pod.status.phase or "Unknown",
                "ready": ready,
                "restarts": restarts,
                "node": pod.spec.node_name or "Unknown",
                "labels": pod.metadata.labels or {},
            })
        return result
    except ApiException as e:
        logger.error("Erreur list_pods : " + str(e))
        raise


def get_pod_status(pod_name: str, namespace: str) -> dict:
    """
    Retourne le statut detaille d un pod specifique.
    Inclut les conditions, les container states et les events recents.
    """
    try:
        pod = _core_v1.read_namespaced_pod(
            name=pod_name, namespace=namespace
        )
        container_statuses = pod.status.container_statuses or []
        conditions = pod.status.conditions or []

        containers = []
        for cs in container_statuses:
            state = "unknown"
            reason = ""
            if cs.state.running:
                state = "running"
            elif cs.state.waiting:
                state = "waiting"
                reason = cs.state.waiting.reason or ""
            elif cs.state.terminated:
                state = "terminated"
                reason = cs.state.terminated.reason or ""

            containers.append({
                "name": cs.name,
                "ready": cs.ready,
                "restart_count": cs.restart_count,
                "state": state,
                "reason": reason,
            })

        return {
            "name": pod.metadata.name,
            "namespace": pod.metadata.namespace,
            "phase": pod.status.phase or "Unknown",
            "conditions": [
                {"type": c.type, "status": c.status}
                for c in conditions
            ],
            "containers": containers,
            "host_ip": pod.status.host_ip or "",
            "pod_ip": pod.status.pod_ip or "",
        }
    except ApiException as e:
        logger.error("Erreur get_pod_status : " + str(e))
        raise


def read_pod_logs(pod_name: str, namespace: str,
                  tail_lines: int = 50) -> str:
    """
    Lit les logs d un pod.
    tail_lines : nombre de lignes a retourner depuis la fin.
    Gere les pods crashés via previous=True.
    """
    try:
        # Essaie de lire les logs du container courant
        logs = _core_v1.read_namespaced_pod_log(
            name=pod_name,
            namespace=namespace,
            tail_lines=tail_lines,
        )
        return logs or "(aucun log disponible)"
    except ApiException:
        try:
            # Si le pod a crash, lit les logs du container precedent
            logs = _core_v1.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                tail_lines=tail_lines,
                previous=True,
            )
            return "[LOGS DU CONTAINER PRECEDENT]\n" + (logs or "(vide)")
        except ApiException as e2:
            return "Impossible de lire les logs : " + str(e2.reason)


def restart_pod(pod_name: str, namespace: str) -> dict:
    """
    Redémarre un pod en le supprimant (Kubernetes le recrée automatiquement).
    Retourne le statut de l operation.
    """
    try:
        _core_v1.delete_namespaced_pod(
            name=pod_name,
            namespace=namespace,
        )
        return {
            "success": True,
            "message": "Pod '" + pod_name + "' supprime. "
                       "Kubernetes va le recreer automatiquement.",
            "action": "DELETE_AND_RECREATE",
        }
    except ApiException as e:
        logger.error("Erreur restart_pod : " + str(e))
        return {
            "success": False,
            "message": "Echec suppression pod : " + str(e.reason),
            "action": "FAILED",
        }


def get_deployment_pods(deployment_name: str,
                        namespace: str) -> list[dict]:
    """
    Retourne tous les pods appartenant a un deployment specifique.
    Utilise le label selector du deployment.
    """
    try:
        deploy = _apps_v1.read_namespaced_deployment(
            name=deployment_name, namespace=namespace
        )
        selector = deploy.spec.selector.match_labels
        label_selector = ",".join(
            k + "=" + v for k, v in selector.items()
        )
        pods = _core_v1.list_namespaced_pod(
            namespace=namespace,
            label_selector=label_selector,
        )
        return [{"name": p.metadata.name,
                 "phase": p.status.phase} for p in pods.items]
    except ApiException as e:
        logger.error("Erreur get_deployment_pods : " + str(e))
        raise
