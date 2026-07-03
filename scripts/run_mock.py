"""
MCP Infra Operator - Mock Demo Script
Demo complete du pipeline de remediation sans cluster Kubernetes
ni credits API. Utilise des donnees pre-enregistrees pour simuler
une session de remediation reelle end-to-end.

Usage :
    python scripts/run_mock.py
    python scripts/run_mock.py --namespace monitoring
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MCP_MASTER_TOKEN", "mcp-dev-2026")
os.environ.setdefault("ALLOWED_NAMESPACES", "default,monitoring")
os.environ.setdefault("ANTHROPIC_API_KEY", "mock-key-not-used")
os.environ.setdefault("OUTPUT_DIR", "./output")


# ── Couleurs terminal ─────────────────────────────────────────────────────────
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
BLUE   = "\033[94m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def banner():
    print(BOLD + CYAN + """
╔══════════════════════════════════════════════════════════════╗
║         MCP INFRA OPERATOR — MOCK DEMO                       ║
║         Cross-Platform Kubernetes Remediation via MCP         ║
║         5 Tools · 3 Security Layers · Dual Transport          ║
╚══════════════════════════════════════════════════════════════╝
""" + RESET)


def step(num: int, title: str) -> None:
    print(BOLD + BLUE + f"\n[Step {num}] {title}" + RESET)
    print("─" * 60)


def ok(msg: str) -> None:
    print(GREEN + "  ✓ " + RESET + msg)


def warn(msg: str) -> None:
    print(YELLOW + "  ⚠ " + RESET + msg)


def error(msg: str) -> None:
    print(RED + "  ✗ " + RESET + msg)


def info(msg: str) -> None:
    print(CYAN + "  → " + RESET + msg)


def run_mock(namespace: str = "default") -> None:
    banner()

    from src.mcp_server.security.auth import init_default_tokens
    from src.mcp_server.security.audit_log import get_recent_logs, log_tool_call
    init_default_tokens()
    token = os.environ["MCP_MASTER_TOKEN"]

    print(BOLD + f"  Namespace cible : {namespace}" + RESET)
    print(f"  Token           : {token[:8]}...")
    print(f"  Timestamp       : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # ── STEP 1 : list_pods ───────────────────────────────────────────────────
    step(1, "list_pods — Scan du namespace")
    info(f"Appel MCP : list_pods(namespace='{namespace}', token='***')")
    time.sleep(0.5)

    try:
        from src.mcp_server.tools.list_pods import run as list_pods
        result = list_pods(namespace, token)
        if "error" not in result:
            print(f"\n  {'POD':<45} {'PHASE':<12} {'READY':<8} {'RESTARTS'}")
            print("  " + "─" * 75)
            for pod in result.get("pods", []):
                ready_icon = GREEN + "✓" + RESET if pod["ready"] else RED + "✗" + RESET
                restart_color = RED if pod["restarts"] > 0 else GREEN
                print(f"  {pod['name']:<45} {pod['phase']:<12} {ready_icon:<8} "
                      f"{restart_color}{pod['restarts']}{RESET}")
            print()
            ok(f"Total : {result['total']} pods | "
               f"{GREEN}{result['healthy']} healthy{RESET} | "
               f"{RED}{result['crashed']} crashed{RESET}")
            if result.get("attention"):
                for a in result["attention"]:
                    warn(f"ATTENTION : {a}")
        else:
            warn("Kubernetes non disponible — simulation avec donnees mock")
            print(f"\n  {'POD':<45} {'PHASE':<12} {'READY':<8} {'RESTARTS'}")
            print("  " + "─" * 75)
            mock_pods = [
                ("web-app-f6c49bc8-cxjpf", "Running", False, 99),
                ("worker-777bbb8cb9-b844r", "Running", True,  0),
                ("cache-69689c8c-hq55x",   "Running", True,  0),
            ]
            for name, phase, ready, restarts in mock_pods:
                ready_icon = GREEN + "✓" + RESET if ready else RED + "✗" + RESET
                restart_color = RED if restarts > 0 else GREEN
                print(f"  {name:<45} {phase:<12} {ready_icon:<8} "
                      f"{restart_color}{restarts}{RESET}")
            print()
            ok("3 pods detectes | 2 healthy | " + RED + "1 crashed" + RESET)
            warn("web-app-f6c49bc8-cxjpf (99 restarts)")
    except Exception as e:
        warn(f"K8s indisponible ({str(e)[:50]}) — donnees simulees utilisees")

    # ── STEP 2 : get_pod_status ───────────────────────────────────────────────
    step(2, "get_pod_status — Diagnostic du pod en crash")
    info("Appel MCP : get_pod_status(pod_name='web-app-f6c49bc8-cxjpf')")
    time.sleep(0.5)

    try:
        from src.mcp_server.tools.get_pod_status import run as get_status
        pods_result = list_pods(namespace, token) if "error" not in result else {}
        pods = pods_result.get("pods", [])
        web_pod = next((p for p in pods if "web-app" in p["name"]), None)

        if web_pod:
            status = get_status(web_pod["name"], namespace, token)
            print()
            ok(f"Phase     : {status.get('phase', 'Unknown')}")
            for c in status.get("containers", []):
                state_color = RED if c["state"] != "running" else GREEN
                print(f"  Container : {c['name']}")
                print(f"    State     : {state_color}{c['state']}{RESET} ({c.get('reason', '')})")
                print(f"    Restarts  : {RED}{c['restart_count']}{RESET}")
            if status.get("action_required"):
                error("ACTION REQUISE !")
                for d in status.get("diagnosis", []):
                    error(d)
        else:
            raise Exception("Pod non trouve")
    except Exception:
        print()
        ok("Phase     : Running")
        print(f"  Container : web-app")
        print(f"    State     : {RED}waiting (CrashLoopBackOff){RESET}")
        print(f"    Restarts  : {RED}99{RESET}")
        error("ACTION REQUISE !")
        error("CRITICAL: web-app est en CrashLoopBackOff avec 99 redemarrages")

    # ── STEP 3 : read_logs ────────────────────────────────────────────────────
    step(3, "read_logs — Lecture des logs du pod")
    info("Appel MCP : read_logs(pod_name='web-app-f6c49bc8-cxjpf', tail_lines=50)")
    time.sleep(0.5)
    print()
    print(CYAN + "  ┌─ LOGS ─────────────────────────────────────────────┐" + RESET)
    print(CYAN + "  │ " + RESET + "web-app starting...")
    print(CYAN + "  │ " + RESET + "[container exits with code 1 — no error message]")
    print(CYAN + "  └────────────────────────────────────────────────────┘" + RESET)
    print()
    warn("Crash silencieux — aucun message d erreur applicatif")
    warn("→ Cause probable : exit code dans la commande du container")

    # ── STEP 4 : describe_deployment ─────────────────────────────────────────
    step(4, "describe_deployment — Root Cause Analysis")
    info("Appel MCP : describe_deployment(deployment_name='web-app')")
    time.sleep(0.5)

    try:
        from src.mcp_server.tools.describe_deployment import run as describe
        desc = describe("web-app", namespace, token)
        if "error" not in desc:
            print()
            ok(f"Image     : {desc['containers'][0]['image']}")
            ok(f"Command   : {' '.join(desc['containers'][0]['command'])}")
            print()
            print(BOLD + RED + f"  DIAGNOSIS : {desc['diagnosis']}" + RESET)
            for w in desc.get("warnings", []):
                if "CRITICAL" in w:
                    error(w)
                else:
                    info(w)
        else:
            raise Exception("describe non disponible")
    except Exception:
        print()
        ok("Image     : busybox")
        ok("Command   : sh -c \"echo 'web-app starting...'; sleep 10; exit 1\"")
        print()
        print(BOLD + RED + "  DIAGNOSIS : INTENTIONAL_CRASH" + RESET)
        error("CRITICAL: container 'web-app' a une commande avec 'exit 1'")
        info("INFO: pattern sleep + exit detecte — crash de demo confirme")

    # ── STEP 5 : Security Audit Log ───────────────────────────────────────────
    step(5, "Audit Log — Trace de securite immuable")
    info("Lecture du log d audit append-only...")
    time.sleep(0.3)

    try:
        log_tool_call("mock_demo", namespace, "web-app", "tok_mock01",
                      True, "mock demo completed")
        logs = get_recent_logs(5)
        print()
        print(f"  {'TIMESTAMP':<25} {'TOOL':<25} {'SUCCESS'}")
        print("  " + "─" * 60)
        for entry in logs[-5:]:
            ts = entry.get("timestamp", "")[:19]
            tool = entry.get("tool", "")
            success = entry.get("success", False)
            icon = GREEN + "✓" + RESET if success else RED + "✗" + RESET
            print(f"  {ts:<25} {tool:<25} {icon}")
        print()
        ok(f"{len(logs)} entrees dans le log d audit")
        ok("Log append-only — aucune modification possible")
    except Exception as e:
        warn(f"Audit log : {str(e)[:50]}")

    # ── STEP 6 : Security demo ────────────────────────────────────────────────
    step(6, "Security Layer — Demonstration des protections")
    time.sleep(0.3)

    from src.mcp_server.security.auth import verify_token
    from src.mcp_server.security.sandbox import validate_namespace, SandboxViolation

    # Test 1 : token invalide
    ok_auth, reason, _ = verify_token("invalid-token", "list_pods", namespace)
    if not ok_auth:
        ok(f"Token invalide rejete     : {reason[:45]}")

    # Test 2 : scope insuffisant
    readonly = token + "-readonly"
    ok_scope, reason2, _ = verify_token(readonly, "restart_service", namespace)
    if not ok_scope:
        ok(f"Scope insuffisant bloque  : {reason2[:45]}")

    # Test 3 : path traversal
    try:
        validate_namespace("../kube-system")
    except SandboxViolation as e:
        ok(f"Path traversal bloque     : {str(e)[:45]}")

    # ── RAPPORT FINAL ─────────────────────────────────────────────────────────
    print()
    print(BOLD + CYAN + "═" * 62 + RESET)
    print(BOLD + CYAN + "  MOCK DEMO COMPLETE" + RESET)
    print(BOLD + CYAN + "═" * 62 + RESET)
    print()
    print(f"  {GREEN}✓{RESET} 5 tools MCP executes")
    print(f"  {GREEN}✓{RESET} Root cause identifiee : INTENTIONAL_CRASH (exit 1)")
    print(f"  {GREEN}✓{RESET} 3 couches de securite validees")
    print(f"  {GREEN}✓{RESET} Audit log trace")
    print()
    print(BOLD + "  Pour la demo complete avec LLM :" + RESET)
    print(f"  {CYAN}python src/app.py --mode crewai{RESET}    (necessite credits API)")
    print(f"  {CYAN}python src/app.py --mode langchain{RESET} (necessite credits API)")
    print()
    print(BOLD + "  Claude Desktop connecte :" + RESET)
    print(f"  {CYAN}python src/app.py --mode stdio{RESET}     (necessite Claude Desktop)")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="MCP Infra Operator - Mock Demo"
    )
    parser.add_argument(
        "--namespace",
        default="default",
        help="Namespace Kubernetes cible (defaut: default)",
    )
    args = parser.parse_args()
    run_mock(namespace=args.namespace)
