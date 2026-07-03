"""
MCP Infra Operator - Entry Point Principal
Orchestre tout le pipeline :
  - Serveur MCP (stdio pour Claude Desktop)
  - Agent CrewAI ou LangChain (remediation autonome)
  - Dry-run (validation architecture sans cluster)

Usage :
  python src/app.py --mode stdio          # Lance le serveur MCP pour Claude Desktop
  python src/app.py --mode crewai         # Lance l agent CrewAI
  python src/app.py --mode langchain      # Lance l agent LangChain
  python src/app.py --mode dry-run        # Validation architecture
  python src/app.py --mode mock           # Demo complete sans API
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime

from src.config import (
    ANTHROPIC_API_KEY,
    OUTPUT_DIR,
    MCP_MASTER_TOKEN,
)

os.makedirs(OUTPUT_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            os.path.join(OUTPUT_DIR,
                "mcp_operator_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
        ),
    ],
)
logger = logging.getLogger("MCP-Operator")


def run_dry_check() -> None:
    """Valide l architecture complete sans appel LLM ni cluster."""
    logger.info("Dry-run : validation de l architecture...")
    try:
        from src.config import ALLOWED_NAMESPACES, MCP_SERVER_PORT
        from src.mcp_server.security.auth import init_default_tokens, verify_token
        from src.mcp_server.security.sandbox import validate_namespace, SandboxViolation
        from src.mcp_server.security.audit_log import log_tool_call
        from src.mcp_server.tools.list_pods import run as list_pods
        from src.mcp_server.tools.get_pod_status import run as get_pod_status
        from src.mcp_server.tools.read_logs import run as read_logs
        from src.mcp_server.tools.restart_service import run as restart_service
        from src.mcp_server.tools.describe_deployment import run as describe_deployment
        from src.agents.crewai_agent import create_remediation_crew
        from src.agents.langchain_agent import create_langchain_agent

        logger.info("Imports OK")
        logger.info("Namespaces autorises  : " + str(ALLOWED_NAMESPACES))
        logger.info("MCP Server port       : " + str(MCP_SERVER_PORT))
        logger.info("Tools MCP             : 5 (list_pods, get_pod_status, read_logs, describe_deployment, restart_service)")
        logger.info("Frameworks            : CrewAI + LangChain + LangGraph")
        logger.info("Claude Desktop config : claude_desktop_config.json")

        print("")
        print("=" * 60)
        print("  DRY-RUN PASSE - MCP Infra Operator pret")
        print("  5 tools MCP | 3 couches securite | dual-transport")
        print("  CrewAI + LangChain agnostiques")
        print("=" * 60)

    except ImportError as e:
        logger.error("Import error : " + str(e))
        sys.exit(1)


def run_stdio_server() -> None:
    """Lance le serveur MCP en mode stdio pour Claude Desktop."""
    import asyncio
    from src.mcp_server.server import run_stdio
    logger.info("Demarrage MCP Server stdio...")
    asyncio.run(run_stdio())


def run_crewai_agent(namespace: str) -> None:
    """Lance l agent de remediation CrewAI."""
    if not ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY manquante dans .env")
        sys.exit(1)

    from src.agents.crewai_agent import run_remediation
    logger.info("Demarrage agent CrewAI | namespace=" + namespace)
    result = run_remediation(namespace=namespace)

    output_path = os.path.join(OUTPUT_DIR, "crewai_report_" + result["session"] + ".json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print("")
    print("=" * 60)
    print("  CREWAI REMEDIATION COMPLETE")
    print("  Rapport : " + output_path)
    print("=" * 60)


def run_langchain_agent(namespace: str) -> None:
    """Lance l agent de remediation LangChain + LangGraph."""
    if not ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY manquante dans .env")
        sys.exit(1)

    from src.agents.langchain_agent import run_remediation
    logger.info("Demarrage agent LangChain | namespace=" + namespace)
    result = run_remediation(namespace=namespace)

    output_path = os.path.join(OUTPUT_DIR, "langchain_report_" + result["session"] + ".json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print("")
    print("=" * 60)
    print("  LANGCHAIN REMEDIATION COMPLETE")
    print("  Framework : " + result["framework"])
    print("  Rapport   : " + output_path)
    print("=" * 60)


def run_mock() -> None:
    """Demo complete du pipeline sans credits API."""
    from src.mcp_server.security.auth import init_default_tokens
    from src.mcp_server.tools.list_pods import run as list_pods
    from src.mcp_server.tools.get_pod_status import run as get_pod_status
    from src.mcp_server.tools.read_logs import run as read_logs
    from src.mcp_server.tools.describe_deployment import run as describe_deployment

    init_default_tokens()
    token = MCP_MASTER_TOKEN

    print("")
    print("=" * 60)
    print("  MCP INFRA OPERATOR - MOCK DEMO")
    print("  Pipeline complet sans credits API")
    print("=" * 60)

    print("\n[Step 1] list_pods - namespace: default")
    result = list_pods("default", token)
    if "error" not in result:
        print("  Total pods   :", result.get("total", 0))
        print("  Crashed pods :", result.get("crashed", 0))
        print("  Attention    :", result.get("attention", []))
    else:
        print("  Kubernetes non disponible (normal en mode mock sans cluster)")

    print("\n[Step 2] describe_deployment - web-app")
    result2 = describe_deployment("web-app", "default", token)
    if "error" not in result2:
        print("  Diagnosis    :", result2.get("diagnosis"))
        print("  Warnings     :", result2.get("warnings", []))
    else:
        print("  " + result2.get("detail", "Non disponible sans cluster"))

    print("\n[Step 3] Security audit log")
    from src.mcp_server.security.audit_log import get_recent_logs
    logs = get_recent_logs(3)
    print("  Entrees audit :", len(logs))
    for entry in logs:
        print("  -", entry.get("tool"), "|", entry.get("timestamp", "")[:19])

    print("")
    print("=" * 60)
    print("  MOCK DEMO COMPLETE")
    print("  Pour la demo complete : demarrer Minikube + crewai/langchain")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="MCP Infra Operator - Cross-Platform Kubernetes Remediation"
    )
    parser.add_argument(
        "--mode",
        choices=["stdio", "crewai", "langchain", "dry-run", "mock"],
        default="dry-run",
        help="Mode d execution",
    )
    parser.add_argument(
        "--namespace",
        default="default",
        help="Namespace Kubernetes cible (defaut: default)",
    )
    args = parser.parse_args()

    print("")
    print("=" * 60)
    print("  MCP Infra Operator")
    print("  Cross-Platform Infrastructure Operator via MCP")
    print("  Mode : " + args.mode)
    print("=" * 60)

    if args.mode == "dry-run":
        run_dry_check()
    elif args.mode == "stdio":
        run_stdio_server()
    elif args.mode == "crewai":
        run_crewai_agent(args.namespace)
    elif args.mode == "langchain":
        run_langchain_agent(args.namespace)
    elif args.mode == "mock":
        run_mock()


if __name__ == "__main__":
    main()
