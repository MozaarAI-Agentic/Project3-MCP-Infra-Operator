"""
MCP Infra Operator - Serveur MCP Principal
Expose 4 tools Kubernetes via le protocole MCP.

Dual-transport :
  - stdio   : pour Claude Desktop (connexion directe)
  - HTTP    : pour le client agent Python (CrewAI / LangChain)

Chaque tool passe par 3 couches de securite :
  1. Sandbox (namespace validation + path traversal protection)
  2. Token-scoped auth (scope READ ou WRITE par tool)
  3. Audit log immuable (chaque appel tracé)
"""

import asyncio
import logging
import os
import sys

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

from src.mcp_server.security.auth import init_default_tokens
from src.mcp_server.tools.list_pods import run as tool_list_pods
from src.mcp_server.tools.get_pod_status import run as tool_get_pod_status
from src.mcp_server.tools.read_logs import run as tool_read_logs
from src.mcp_server.tools.restart_service import run as tool_restart_service
from src.mcp_server.tools.describe_deployment import run as tool_describe_deployment
from src.config import MCP_SERVER_NAME, MCP_MASTER_TOKEN

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
logger = logging.getLogger("MCP-Server")

# Initialisation des tokens de securite au demarrage
init_default_tokens()
logger.info("Tokens de securite initialises")

# Creation du serveur MCP
server = Server(MCP_SERVER_NAME)


# ── Definition des tools ──────────────────────────────────────────────────────

@server.list_tools()
async def list_tools() -> list[types.Tool]:
    """Retourne la liste des tools disponibles avec leurs schemas."""
    return [
        types.Tool(
            name="list_pods",
            description=(
                "Liste tous les pods d un namespace Kubernetes avec "
                "leur statut, nombre de redemarrages et sante. "
                "Identifie automatiquement les pods en crash."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "namespace": {
                        "type": "string",
                        "description": "Namespace Kubernetes cible (ex: default)",
                    },
                    "token": {
                        "type": "string",
                        "description": "Token d authentification MCP",
                    },
                },
                "required": ["namespace", "token"],
            },
        ),
        types.Tool(
            name="get_pod_status",
            description=(
                "Retourne le statut detaille d un pod specifique : "
                "phase, etat des containers, nombre de redemarrages, "
                "conditions et diagnostic automatique (CrashLoopBackOff, etc)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "pod_name": {
                        "type": "string",
                        "description": "Nom exact du pod Kubernetes",
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Namespace Kubernetes cible",
                    },
                    "token": {
                        "type": "string",
                        "description": "Token d authentification MCP",
                    },
                },
                "required": ["pod_name", "namespace", "token"],
            },
        ),
        types.Tool(
            name="read_logs",
            description=(
                "Lit les logs d un pod Kubernetes. "
                "Gere automatiquement les pods crashés en lisant "
                "les logs du container precedent. "
                "Detecte les patterns d erreur courants."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "pod_name": {
                        "type": "string",
                        "description": "Nom exact du pod Kubernetes",
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Namespace Kubernetes cible",
                    },
                    "token": {
                        "type": "string",
                        "description": "Token d authentification MCP",
                    },
                    "tail_lines": {
                        "type": "integer",
                        "description": "Nombre de lignes a retourner (max 200, defaut 50)",
                        "default": 50,
                    },
                },
                "required": ["pod_name", "namespace", "token"],
            },
        ),
        types.Tool(
            name="describe_deployment",
            description=(
                "Lit la specification complete d un deployment Kubernetes : "
                "image, commande, env vars, resource limits, liveness/readiness probes. "
                "Detecte automatiquement les causes de crash : exit code intentionnel, "
                "probes trop agressives, variables manquantes. "
                "Toujours appeler avant restart_service pour comprendre le root cause."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "deployment_name": {
                        "type": "string",
                        "description": "Nom du deployment Kubernetes (ex: web-app)",
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Namespace Kubernetes cible",
                    },
                    "token": {
                        "type": "string",
                        "description": "Token d authentification MCP",
                    },
                },
                "required": ["deployment_name", "namespace", "token"],
            },
        ),
        types.Tool(
            name="restart_service",
            description=(
                "ACTION DESTRUCTIVE - Redémarre un pod Kubernetes "
                "en le supprimant. Kubernetes le recrée automatiquement "
                "via le ReplicaSet. Requiert scope WRITE et confirm=True. "
                "Toujours verifier les logs avant de redemarrer."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "pod_name": {
                        "type": "string",
                        "description": "Nom exact du pod a redemarrer",
                    },
                    "namespace": {
                        "type": "string",
                        "description": "Namespace Kubernetes cible",
                    },
                    "token": {
                        "type": "string",
                        "description": "Token d authentification MCP (scope WRITE requis)",
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "Doit etre true pour executer le redemarrage",
                        "default": False,
                    },
                },
                "required": ["pod_name", "namespace", "token"],
            },
        ),
    ]


# ── Execution des tools ───────────────────────────────────────────────────────

@server.call_tool()
async def call_tool(name: str,
                    arguments: dict) -> list[types.TextContent]:
    """
    Router principal - dispatche vers le bon tool.
    Tous les appels passent par les 3 couches de securite
    implementees dans chaque tool individuellement.
    """
    logger.info("Tool appele : " + name + " | args : " + str(
        {k: v for k, v in arguments.items() if k != "token"}
    ))

    try:
        if name == "list_pods":
            result = tool_list_pods(
                namespace=arguments["namespace"],
                token=arguments["token"],
            )

        elif name == "get_pod_status":
            result = tool_get_pod_status(
                pod_name=arguments["pod_name"],
                namespace=arguments["namespace"],
                token=arguments["token"],
            )

        elif name == "read_logs":
            result = tool_read_logs(
                pod_name=arguments["pod_name"],
                namespace=arguments["namespace"],
                token=arguments["token"],
                tail_lines=arguments.get("tail_lines", 50),
            )

        elif name == "describe_deployment":
            result = tool_describe_deployment(
                deployment_name=arguments["deployment_name"],
                namespace=arguments["namespace"],
                token=arguments["token"],
            )

        elif name == "restart_service":
            result = tool_restart_service(
                pod_name=arguments["pod_name"],
                namespace=arguments["namespace"],
                token=arguments["token"],
                confirm=arguments.get("confirm", False),
            )

        else:
            result = {"error": "TOOL_NOT_FOUND", "tool": name}

    except KeyError as e:
        result = {
            "error": "MISSING_ARGUMENT",
            "detail": "Argument manquant : " + str(e),
        }
    except Exception as e:
        logger.error("Erreur tool " + name + " : " + str(e))
        result = {"error": "INTERNAL_ERROR", "detail": str(e)}

    import json
    return [types.TextContent(
        type="text",
        text=json.dumps(result, indent=2, ensure_ascii=False),
    )]


# ── Entry points ──────────────────────────────────────────────────────────────

async def run_stdio():
    """Lance le serveur en mode stdio pour Claude Desktop."""
    logger.info("Demarrage MCP Server en mode stdio...")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main():
    """Point d entree principal."""
    mode = sys.argv[1] if len(sys.argv) > 1 else "stdio"

    if mode == "stdio":
        logger.info("Mode : stdio (Claude Desktop)")
        asyncio.run(run_stdio())
    else:
        logger.error("Mode inconnu : " + mode)
        logger.error("Usage : python -m src.mcp_server.server [stdio]")
        sys.exit(1)


if __name__ == "__main__":
    main()



