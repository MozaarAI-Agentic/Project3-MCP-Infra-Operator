"""
MCP Infra Operator - CrewAI Autonomous Remediation Agent
Agent de remediation autonome qui detecte et repare les pods en crash
sans intervention humaine via le protocole MCP.
"""

import asyncio
import json
import logging
import os
from datetime import datetime

import httpx
from crewai import Agent, Crew, Task, Process
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from src.config import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    MCP_SERVER_HOST,
    MCP_SERVER_PORT,
    MCP_MASTER_TOKEN,
    MAX_REMEDIATION_STEPS,
)

logger = logging.getLogger(__name__)

MCP_BASE_URL = "http://" + MCP_SERVER_HOST + ":" + str(MCP_SERVER_PORT)


# ── MCP Tool Wrappers pour CrewAI ─────────────────────────────────────────────
# Chaque tool CrewAI appelle le serveur MCP via HTTP

class ListPodsInput(BaseModel):
    namespace: str = Field(description="Namespace Kubernetes cible")

class ListPodsTool(BaseTool):
    name: str = "list_pods"
    description: str = (
        "Liste tous les pods d un namespace Kubernetes. "
        "Identifie automatiquement les pods en crash ou CrashLoopBackOff."
    )
    args_schema: type[BaseModel] = ListPodsInput

    def _run(self, namespace: str) -> str:
        return asyncio.run(self._call_mcp("list_pods", {
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        }))

    async def _call_mcp(self, tool: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                MCP_BASE_URL + "/tools/" + tool,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)


class GetPodStatusInput(BaseModel):
    pod_name: str = Field(description="Nom exact du pod Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")

class GetPodStatusTool(BaseTool):
    name: str = "get_pod_status"
    description: str = (
        "Retourne le statut detaille d un pod : phase, containers, "
        "restart count, et diagnostic automatique CrashLoopBackOff."
    )
    args_schema: type[BaseModel] = GetPodStatusInput

    def _run(self, pod_name: str, namespace: str) -> str:
        return asyncio.run(self._call_mcp("get_pod_status", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        }))

    async def _call_mcp(self, tool: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                MCP_BASE_URL + "/tools/" + tool,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)


class ReadLogsInput(BaseModel):
    pod_name: str = Field(description="Nom exact du pod Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")
    tail_lines: int = Field(default=50, description="Nombre de lignes de logs")

class ReadLogsTool(BaseTool):
    name: str = "read_logs"
    description: str = (
        "Lit les logs d un pod Kubernetes. "
        "Detecte automatiquement les patterns d erreur."
    )
    args_schema: type[BaseModel] = ReadLogsInput

    def _run(self, pod_name: str, namespace: str, tail_lines: int = 50) -> str:
        return asyncio.run(self._call_mcp("read_logs", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
            "tail_lines": tail_lines,
        }))

    async def _call_mcp(self, tool: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                MCP_BASE_URL + "/tools/" + tool,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)


class DescribeDeploymentInput(BaseModel):
    deployment_name: str = Field(description="Nom du deployment Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")

class DescribeDeploymentTool(BaseTool):
    name: str = "describe_deployment"
    description: str = (
        "Lit la spec complete d un deployment : image, commande, "
        "env vars, probes, resource limits. "
        "Detecte les causes de crash avant de redemarrer."
    )
    args_schema: type[BaseModel] = DescribeDeploymentInput

    def _run(self, deployment_name: str, namespace: str) -> str:
        return asyncio.run(self._call_mcp("describe_deployment", {
            "deployment_name": deployment_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        }))

    async def _call_mcp(self, tool: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                MCP_BASE_URL + "/tools/" + tool,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)


class RestartServiceInput(BaseModel):
    pod_name: str = Field(description="Nom exact du pod a redemarrer")
    namespace: str = Field(description="Namespace Kubernetes cible")

class RestartServiceTool(BaseTool):
    name: str = "restart_service"
    description: str = (
        "Redémarre un pod Kubernetes en le supprimant. "
        "Kubernetes le recrée automatiquement. "
        "Utiliser seulement apres avoir lu les logs et le statut."
    )
    args_schema: type[BaseModel] = RestartServiceInput

    def _run(self, pod_name: str, namespace: str) -> str:
        return asyncio.run(self._call_mcp("restart_service", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
            "confirm": True,
        }))

    async def _call_mcp(self, tool: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                MCP_BASE_URL + "/tools/" + tool,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)


# ── CrewAI Agent ──────────────────────────────────────────────────────────────

def create_remediation_crew(namespace: str, alert: dict) -> Crew:
    """
    Cree un Crew CrewAI pour la remediation autonome d un incident.

    Args:
        namespace : namespace Kubernetes affecte
        alert     : payload de l alerte Prometheus

    Returns:
        Crew configure et pret a executer
    """
    tools = [
        ListPodsTool(),
        GetPodStatusTool(),
        ReadLogsTool(),
        DescribeDeploymentTool(),
        RestartServiceTool(),
    ]

    # Agent SRE autonome
    sre_agent = Agent(
        role="Senior Site Reliability Engineer",
        goal=(
            "Diagnostiquer et remedier les incidents Kubernetes de maniere "
            "autonome en utilisant les tools MCP disponibles. "
            "Toujours lire les logs et le statut avant toute action. "
            "Ne jamais redemarrer un pod sans comprendre la cause du crash."
        ),
        backstory=(
            "Tu es un SRE senior avec 10 ans d experience sur Kubernetes. "
            "Tu suis toujours ce processus : "
            "1. Lister les pods pour identifier les problemes. "
            "2. Lire les logs du pod en crash. "
            "3. Verifier le statut detaille. "
            "4. Decrire le deployment pour trouver la root cause. "
            "5. Decider si un restart est justifie. "
            "Tu documentes chaque etape et expliques ton raisonnement."
        ),
        tools=tools,
        llm="claude-" + CLAUDE_MODEL,
        verbose=True,
        max_iter=MAX_REMEDIATION_STEPS,
    )

    # Task de remediation
    remediation_task = Task(
        description=(
            "Une alerte Prometheus a ete recue pour le namespace '" + namespace + "'.\n"
            "Details de l alerte : " + json.dumps(alert, indent=2) + "\n\n"
            "INSTRUCTIONS :\n"
            "1. Lister tous les pods dans le namespace '" + namespace + "'\n"
            "2. Identifier les pods en crash ou CrashLoopBackOff\n"
            "3. Pour chaque pod problematique :\n"
            "   a. Lire ses logs (tail_lines=50)\n"
            "   b. Verifier son statut detaille\n"
            "   c. Decrire son deployment pour trouver la root cause\n"
            "4. Si la cause est identifiee et qu un restart peut aider : redemarrer\n"
            "5. Verifier que le pod se retablit apres le restart\n"
            "6. Produire un rapport de remediation structure\n"
        ),
        expected_output=(
            "Un rapport de remediation JSON avec :\n"
            "- incident_summary : description du probleme detecte\n"
            "- root_cause : cause identifiee (ou UNKNOWN)\n"
            "- actions_taken : liste des actions effectuees\n"
            "- outcome : RESOLVED / PARTIALLY_RESOLVED / UNRESOLVED\n"
            "- recommendations : prochaines etapes si non resolu\n"
        ),
        agent=sre_agent,
    )

    return Crew(
        agents=[sre_agent],
        tasks=[remediation_task],
        process=Process.sequential,
        verbose=True,
    )


def run_remediation(namespace: str = "default", alert: dict = None) -> dict:
    """
    Point d entree synchrone pour lancer la remediation CrewAI.

    Args:
        namespace : namespace Kubernetes cible
        alert     : payload alerte Prometheus (optionnel)

    Returns:
        dict avec le rapport de remediation
    """
    if alert is None:
        alert = {
            "alertname": "PodCrashLoopBackOff",
            "namespace": namespace,
            "severity": "critical",
            "timestamp": datetime.now().isoformat(),
        }

    logger.info("Demarrage remediation CrewAI | namespace=" + namespace)
    crew = create_remediation_crew(namespace, alert)
    result = crew.kickoff()

    return {
        "session": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "namespace": namespace,
        "alert": alert,
        "result": str(result),
    }


if __name__ == "__main__":
    import sys
    ns = sys.argv[1] if len(sys.argv) > 1 else "default"
    report = run_remediation(namespace=ns)
    print(json.dumps(report, indent=2, ensure_ascii=False))
