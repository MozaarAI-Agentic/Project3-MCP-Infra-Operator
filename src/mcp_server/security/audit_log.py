"""
MCP Infra Operator - Audit Log Immuable
Chaque appel de tool MCP est enregistre avec :
- timestamp, tool, namespace, pod, token_id, resultat
Le fichier .jsonl est append-only - aucune modification possible.
"""

import json
import os
from datetime import datetime, timezone
from typing import Optional

from src.config import AUDIT_LOG_PATH, OUTPUT_DIR


def _ensure_log_file() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if not os.path.exists(AUDIT_LOG_PATH):
        open(AUDIT_LOG_PATH, "w").close()


def log_tool_call(
    tool_name: str,
    namespace: str,
    pod_name: str,
    token_id: str,
    success: bool,
    result_summary: str,
    error: Optional[str] = None,
) -> dict:
    """
    Enregistre un appel de tool dans le log immuable.
    Utilise append-only (mode 'a') - jamais d ecrasement.
    Retourne l entree de log creee.
    """
    _ensure_log_file()

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool_name,
        "namespace": namespace,
        "pod": pod_name,
        "token_id": token_id,
        "success": success,
        "result": result_summary,
        "error": error,
    }

    # append-only : chaque ligne est un JSON independant
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    return entry


def log_security_violation(
    tool_name: str,
    namespace: str,
    token_id: str,
    violation_type: str,
    details: str,
) -> dict:
    """Enregistre une violation de securite avec niveau CRITICAL."""
    _ensure_log_file()

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "CRITICAL",
        "event": "SECURITY_VIOLATION",
        "violation_type": violation_type,
        "tool": tool_name,
        "namespace": namespace,
        "token_id": token_id,
        "details": details,
    }

    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    return entry


def get_recent_logs(n: int = 20) -> list:
    """Retourne les n derniers evenements du log."""
    _ensure_log_file()
    with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()
    entries = []
    for line in lines[-n:]:
        line = line.strip()
        if line:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return entries
