"""
MCP Infra Operator - Token-Scoped Authentication
Chaque tool MCP a ses propres permissions.
Un token avec scope read ne peut jamais appeler restart_service.
"""

import hashlib
import os
from dataclasses import dataclass, field
from typing import Optional

from src.config import MCP_MASTER_TOKEN


# ── Scopes disponibles ────────────────────────────────────────────────────────
SCOPE_READ    = "read"       # list_pods, get_pod_status, read_logs
SCOPE_WRITE   = "write"      # restart_service
SCOPE_ADMIN   = "admin"      # tous les droits


# ── Mapping tool → scope requis ───────────────────────────────────────────────
TOOL_SCOPE_MAP = {
    "list_pods":       SCOPE_READ,
    "get_pod_status":  SCOPE_READ,
    "read_logs":       SCOPE_READ,
    "restart_service": SCOPE_WRITE,
    "describe_deployment": SCOPE_READ,
}


@dataclass
class TokenClaims:
    """Represente les droits associes a un token."""
    token_id: str
    scope: str
    allowed_namespaces: list = field(default_factory=list)
    description: str = ""

    def can_call(self, tool_name: str) -> bool:
        """Verifie si ce token peut appeler un tool donne."""
        required = TOOL_SCOPE_MAP.get(tool_name, SCOPE_ADMIN)
        if self.scope == SCOPE_ADMIN:
            return True
        if self.scope == SCOPE_WRITE:
            return required in (SCOPE_READ, SCOPE_WRITE)
        if self.scope == SCOPE_READ:
            return required == SCOPE_READ
        return False


# ── Registre des tokens (en memoire pour la demo) ────────────────────────────
# En production : remplacer par Redis ou Vault
_TOKEN_REGISTRY: dict[str, TokenClaims] = {}


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def register_token(raw_token: str, scope: str,
                   namespaces: list, description: str = "") -> TokenClaims:
    """Enregistre un token dans le registre."""
    hashed = _hash_token(raw_token)
    claims = TokenClaims(
        token_id=hashed[:16],
        scope=scope,
        allowed_namespaces=namespaces,
        description=description,
    )
    _TOKEN_REGISTRY[hashed] = claims
    return claims


def verify_token(raw_token: str, tool_name: str,
                 namespace: str) -> tuple[bool, str, Optional[TokenClaims]]:
    """
    Verifie qu un token est valide pour un tool et un namespace.
    Retourne (authorized, reason, claims).
    """
    hashed = _hash_token(raw_token)

    if hashed not in _TOKEN_REGISTRY:
        return False, "Token invalide ou non enregistre", None

    claims = _TOKEN_REGISTRY[hashed]

    if not claims.can_call(tool_name):
        return False, (
            "Scope insuffisant : tool '" + tool_name +
            "' requiert '" + TOOL_SCOPE_MAP.get(tool_name, "admin") +
            "', token a '" + claims.scope + "'"
        ), claims

    if namespace not in claims.allowed_namespaces:
        return False, (
            "Namespace '" + namespace + "' non autorise pour ce token. "
            "Namespaces autorises : " + str(claims.allowed_namespaces)
        ), claims

    return True, "OK", claims


def init_default_tokens() -> None:
    """
    Initialise les tokens par defaut au demarrage du serveur.
    Token maitre depuis .env + token read-only pour les agents.
    """
    master = os.getenv("MCP_MASTER_TOKEN", MCP_MASTER_TOKEN)
    register_token(
        raw_token=master,
        scope=SCOPE_ADMIN,
        namespaces=["default", "monitoring", "kube-system"],
        description="Master token - admin acces complet",
    )

    read_token = master + "-readonly"
    register_token(
        raw_token=read_token,
        scope=SCOPE_READ,
        namespaces=["default", "monitoring"],
        description="Read-only token - lecture seule",
    )

