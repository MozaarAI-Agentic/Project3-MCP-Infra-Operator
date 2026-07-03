"""
MCP Infra Operator - LangChain Autonomous Remediation Agent
Version LangChain v0.2+ du meme agent de remediation.
Prouve l agnosticisme du serveur MCP :
le meme serveur MCP sert CrewAI ET LangChain sans modification.
"""

import json
import logging
import os
from datetime import datetime
from typing import Optional, Type, List

import httpx
from langchain_anthropic import ChatAnthropic
from langchain_core.tools import BaseTool
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.prebuilt import create_react_agent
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


# ── Appel MCP synchrone ───────────────────────────────────────────────────────

def _call_mcp_sync(tool_name: str, args: dict) -> str:
    """Appel synchrone au serveur MCP via HTTP."""
    try:
        with httpx.Client(timeout=30) as client:
            resp = client.post(
                MCP_BASE_URL + "/tools/" + tool_name,
                json=args,
            )
            return json.dumps(resp.json(), indent=2)
    except httpx.ConnectError:
        return json.dumps({
            "error": "MCP_SERVER_UNREACHABLE",
            "detail": "Serveur MCP non accessible sur " + MCP_BASE_URL,
        })


# ── LangChain Tool Wrappers ───────────────────────────────────────────────────

class ListPodsSchema(BaseModel):
    namespace: str = Field(description="Namespace Kubernetes cible")

class LCListPodsTool(BaseTool):
    name: str = "list_pods"
    description: str = (
        "Liste tous les pods d un namespace Kubernetes avec statut, "
        "restart count et sante. Identifie les pods en CrashLoopBackOff."
    )
    args_schema: Type[BaseModel] = ListPodsSchema

    def _run(self, namespace: str) -> str:
        return _call_mcp_sync("list_pods", {
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        })


class GetPodStatusSchema(BaseModel):
    pod_name: str = Field(description="Nom exact du pod Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")

class LCGetPodStatusTool(BaseTool):
    name: str = "get_pod_status"
    description: str = (
        "Retourne le statut detaille d un pod : phase, containers, "
        "restart count, diagnostic automatique CrashLoopBackOff."
    )
    args_schema: Type[BaseModel] = GetPodStatusSchema

    def _run(self, pod_name: str, namespace: str) -> str:
        return _call_mcp_sync("get_pod_status", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        })


class ReadLogsSchema(BaseModel):
    pod_name: str = Field(description="Nom exact du pod Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")
    tail_lines: int = Field(default=50, description="Nombre de lignes de logs")

class LCReadLogsTool(BaseTool):
    name: str = "read_logs"
    description: str = (
        "Lit les logs d un pod Kubernetes. "
        "Gere les pods crashés. Detecte les patterns d erreur."
    )
    args_schema: Type[BaseModel] = ReadLogsSchema

    def _run(self, pod_name: str, namespace: str,
             tail_lines: int = 50) -> str:
        return _call_mcp_sync("read_logs", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
            "tail_lines": tail_lines,
        })


class DescribeDeploymentSchema(BaseModel):
    deployment_name: str = Field(description="Nom du deployment Kubernetes")
    namespace: str = Field(description="Namespace Kubernetes cible")

class LCDescribeDeploymentTool(BaseTool):
    name: str = "describe_deployment"
    description: str = (
        "Lit la spec complete d un deployment : image, commande, "
        "env vars, probes, resource limits. "
        "Detecte les causes de crash. Appeler avant restart."
    )
    args_schema: Type[BaseModel] = DescribeDeploymentSchema

    def _run(self, deployment_name: str, namespace: str) -> str:
        return _call_mcp_sync("describe_deployment", {
            "deployment_name": deployment_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
        })


class RestartServiceSchema(BaseModel):
    pod_name: str = Field(description="Nom exact du pod a redemarrer")
    namespace: str = Field(description="Namespace Kubernetes cible")

class LCRestartServiceTool(BaseTool):
    name: str = "restart_service"
    description: str = (
        "Redémarre un pod Kubernetes. Action destructive. "
        "Utiliser uniquement apres diagnostic complet."
    )
    args_schema: Type[BaseModel] = RestartServiceSchema

    def _run(self, pod_name: str, namespace: str) -> str:
        return _call_mcp_sync("restart_service", {
            "pod_name": pod_name,
            "namespace": namespace,
            "token": MCP_MASTER_TOKEN,
            "confirm": True,
        })


# ── LangGraph ReAct Agent ─────────────────────────────────────────────────────

SYSTEM_PROMPT = """Tu es un Senior Site Reliability Engineer autonome.
Tu utilises des tools MCP pour diagnostiquer et remedier les incidents Kubernetes.

PROCESSUS OBLIGATOIRE :
1. list_pods pour identifier les pods en crash
2. read_logs pour lire les logs du pod problematique
3. get_pod_status pour verifier le statut detaille
4. describe_deployment pour trouver la root cause
5. restart_service seulement si justifie par le diagnostic

REGLES :
- Ne jamais redemarrer sans avoir lu les logs ET le statut
- Toujours documenter le raisonnement etape par etape
- Si root cause = crash intentionnel, signaler sans redemarrer
- Produire un rapport structure avec root_cause, actions_taken et outcome."""


def create_langchain_agent():
    """
    Cree et retourne un agent LangGraph ReAct configure
    pour la remediation Kubernetes via MCP.
    """
    llm = ChatAnthropic(
        model=CLAUDE_MODEL,
        api_key=ANTHROPIC_API_KEY,
        temperature=0.1,
        max_tokens=4096,
    )

    tools = [
        LCListPodsTool(),
        LCGetPodStatusTool(),
        LCReadLogsTool(),
        LCDescribeDeploymentTool(),
        LCRestartServiceTool(),
    ]

    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=SYSTEM_PROMPT,
    )

    return agent, tools


def run_remediation(namespace: str = "default",
                    alert: Optional[dict] = None) -> dict:
    """
    Point d entree pour lancer la remediation LangChain + LangGraph.

    Args:
        namespace : namespace Kubernetes cible
        alert     : payload alerte Prometheus (optionnel)

    Returns:
        dict avec rapport de remediation
    """
    if alert is None:
        alert = {
            "alertname": "PodCrashLoopBackOff",
            "namespace": namespace,
            "severity": "critical",
            "timestamp": datetime.now().isoformat(),
        }

    logger.info("Demarrage remediation LangChain | namespace=" + namespace)

    agent, tools = create_langchain_agent()

    query = (
        "Une alerte critique a ete recue pour le namespace '" + namespace + "'. "
        "Details : " + json.dumps(alert) + ". "
        "Diagnostique et remedie l incident en suivant le processus SRE. "
        "Produis un rapport structure avec root_cause, actions_taken et outcome."
    )

    result = agent.invoke({
        "messages": [HumanMessage(content=query)]
    })

    last_message = result["messages"][-1]
    output = last_message.content if hasattr(last_message, "content") else str(last_message)

    return {
        "framework": "LangChain + LangGraph",
        "session": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "namespace": namespace,
        "alert": alert,
        "output": output,
        "total_messages": len(result.get("messages", [])),
    }


if __name__ == "__main__":
    import sys
    ns = sys.argv[1] if len(sys.argv) > 1 else "default"
    report = run_remediation(namespace=ns)
    print(json.dumps(report, indent=2, ensure_ascii=False))
