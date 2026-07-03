"""
MCP Infra Operator - Configuration centrale
Tous les parametres sensibles viennent du fichier .env
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM ───────────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL      = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

# ── MCP Server ────────────────────────────────────────────────────────────────
MCP_SERVER_HOST = os.getenv("MCP_SERVER_HOST", "localhost")
MCP_SERVER_PORT = int(os.getenv("MCP_SERVER_PORT", "8000"))
MCP_SERVER_NAME = os.getenv("MCP_SERVER_NAME", "mcp-infra-operator")

# ── Security ──────────────────────────────────────────────────────────────────
# Token maitre pour authentifier les appels entrants
MCP_MASTER_TOKEN = os.getenv("MCP_MASTER_TOKEN", "dev-token-insecure")

# Namespaces Kubernetes autorises (protection path traversal)
ALLOWED_NAMESPACES = os.getenv(
    "ALLOWED_NAMESPACES", "default,monitoring"
).split(",")

# ── Kubernetes ────────────────────────────────────────────────────────────────
# Si vide, utilise le kubeconfig local (~/.kube/config)
KUBECONFIG_PATH = os.getenv("KUBECONFIG_PATH", "")
K8S_IN_CLUSTER  = os.getenv("K8S_IN_CLUSTER", "false").lower() == "true"

# ── Audit Log ─────────────────────────────────────────────────────────────────
BASE_DIR       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR     = os.path.join(BASE_DIR, "output")
AUDIT_LOG_PATH = os.path.join(OUTPUT_DIR, "audit_log.jsonl")

# ── Prometheus Webhook ────────────────────────────────────────────────────────
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "localhost")
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "9000"))

# ── Agent ─────────────────────────────────────────────────────────────────────
MAX_REMEDIATION_STEPS = int(os.getenv("MAX_REMEDIATION_STEPS", "5"))
