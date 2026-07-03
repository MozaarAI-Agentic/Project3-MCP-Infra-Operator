"""
MCP Infra Operator - Namespace Sandbox
Protection contre le path traversal et les acces hors perimetre.
Un agent ne peut jamais sortir des namespaces autorises,
meme si son prompt est manipule pour essayer.
"""

import re
from src.config import ALLOWED_NAMESPACES


# Regex pour valider les noms Kubernetes (RFC 1123)
K8S_NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9\-]*[a-z0-9])?$")
MAX_NAME_LENGTH = 253


class SandboxViolation(Exception):
    """Levee quand une requete viole les regles du sandbox."""
    pass


def validate_namespace(namespace: str) -> None:
    """
    Valide qu un namespace est autorise et bien forme.
    Leve SandboxViolation si la validation echoue.
    """
    if not namespace:
        raise SandboxViolation("Namespace vide - acces refuse")

    if len(namespace) > MAX_NAME_LENGTH:
        raise SandboxViolation(
            "Namespace trop long (" + str(len(namespace)) +
            " chars) - tentative de path traversal possible"
        )

    # Bloque les tentatives de traversal
    suspicious = ["..", "/", "\\", "%", "&", ";", "|", ">", "<", "~"]
    for char in suspicious:
        if char in namespace:
            raise SandboxViolation(
                "Caractere suspect '" + char +
                "' detecte dans le namespace - acces refuse"
            )

    if not K8S_NAME_PATTERN.match(namespace):
        raise SandboxViolation(
            "Namespace '" + namespace +
            "' ne respecte pas le format RFC 1123 Kubernetes"
        )

    if namespace not in ALLOWED_NAMESPACES:
        raise SandboxViolation(
            "Namespace '" + namespace + "' hors perimetre autorise. "
            "Namespaces autorises : " + str(ALLOWED_NAMESPACES)
        )


def validate_pod_name(pod_name: str) -> None:
    """Valide qu un nom de pod est bien forme et sans injection."""
    if not pod_name:
        raise SandboxViolation("Nom de pod vide - acces refuse")

    if len(pod_name) > MAX_NAME_LENGTH:
        raise SandboxViolation("Nom de pod trop long - acces refuse")

    suspicious = ["..", "/", "\\", "%", "&", ";", "|", ">", "<", "$", "`"]
    for char in suspicious:
        if char in pod_name:
            raise SandboxViolation(
                "Caractere suspect '" + char +
                "' detecte dans le nom du pod - acces refuse"
            )


def validate_request(tool_name: str, namespace: str,
                     pod_name: str = "") -> None:
    """
    Point d entree unique pour valider toute requete entrante.
    Appele par chaque tool avant toute interaction avec Kubernetes.
    """
    validate_namespace(namespace)
    if pod_name:
        validate_pod_name(pod_name)
