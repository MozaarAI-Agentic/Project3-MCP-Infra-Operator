<div align="center">

# 🔧 MCP Infra Operator

### *Your Kubernetes cluster is on fire. The agent already fixed it.*

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![MCP](https://img.shields.io/badge/MCP-Protocol-D97757?style=for-the-badge&logo=anthropic&logoColor=white)](https://modelcontextprotocol.io)
[![Claude](https://img.shields.io/badge/Claude-Sonnet_4.6-D97757?style=for-the-badge&logo=anthropic&logoColor=white)](https://anthropic.com)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-1.35+-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)](https://kubernetes.io)
[![CI](https://img.shields.io/badge/CI-passing-22C55E?style=for-the-badge&logo=github-actions&logoColor=white)](./github/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/Tests-40_passed-22C55E?style=for-the-badge)](./tests)
[![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](./LICENSE)


[![HuggingFace](https://img.shields.io/badge/Demo-HuggingFace_Space-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black)](https://huggingface.co/spaces/Mozaar/Project3-MCP-Infra-Operator)

**[🇬🇧 English](#english-version) · [🇫🇷 Français](#version-française)**

---

*The first MCP server that turns a CrashLoopBackOff into a root cause report — autonomously.*

*Built by [Bobby Mozaar](mailto:smozaar@gmail.com) — AI Systems Architect · BigIcks Consulting*

</div>

---

## English Version

### The Problem Every Platform Team Lives With

3 AM. PagerDuty fires. A pod is in CrashLoopBackOff with 99 restarts.

The on-call engineer opens a terminal. Runs `kubectl get pods`. Then `kubectl logs`. Then `kubectl describe deployment`. Reads through walls of YAML. Figures out the root cause. Restarts the pod. Goes back to bed 45 minutes later — exhausted, with nothing to show for it except a closed ticket.

That 45-minute cycle happens hundreds of times a year. The commands are always the same. The reasoning is always the same. The only thing that changes is how tired the engineer is when it happens.

**MCP Infra Operator automates that cycle entirely.**

An autonomous agent — connected to your cluster via the Model Context Protocol — detects the crash, reads the logs, describes the deployment, identifies the root cause, and either resolves it or produces a structured incident report. No human in the loop for the first 80% of incidents. No 3 AM context-switching. Just results.

---

### Impact & Reliability

This is not a proof-of-concept. Every design decision in this project was made with production reliability in mind.

**Security first, always.** Three independent security layers protect every tool call: token-scoped authentication, namespace sandboxing with path traversal protection, and an immutable append-only audit log. An agent cannot be manipulated into touching resources it was never authorized to touch.

**Token budget protection.** The agent will not run forever. Maximum remediation steps are configurable and enforced. If the agent flatlines — if it keeps calling the same tools without making progress — it stops and reports. Your API bill stays predictable.

**Framework agnosticism.** The MCP server is infrastructure. It does not care whether CrewAI or LangChain is calling it. Both frameworks connect to the same server, use the same tools, and produce the same results. This is what composable agentic infrastructure looks like.

**40 automated tests.** Security layers, tool behaviors, mock K8s responses — all tested before any push. The CI pipeline validates the architecture on every commit.

---

### Live Demo — Claude Desktop Connected to Minikube

> Real session. Real cluster. Real autonomous diagnosis.

**Step 1 — Listing all pods and detecting the crash:**

<img src="./assets/image_listPods.png" alt="list_pods tool result" width="700"/>

*Claude called `list_pods` via MCP and immediately identified `web-app` with 99 restarts.*

---

**Step 2 — Reading the pod logs:**

<img src="./assets/read_logs.png" alt="read_logs tool result" width="700"/>

*Logs show a silent crash — `web-app starting...` then nothing. Claude flags this as a crash pattern.*

---

**Step 3 — Getting detailed pod status:**

<img src="./assets/get_pod_status.png" alt="get_pod_status tool result" width="700"/>

*Container state: `waiting (CrashLoopBackOff)`. Action required. Claude diagnoses autonomously.*

---

**Step 4 — Describing the deployment (root cause analysis):**

<img src="./assets/describe_web_app.gif" alt="describe_deployment live demo" width="700"/>

*Claude called `describe_deployment` and found the root cause in seconds:*
*`sh -c "echo 'web-app starting...'; sleep 10; exit 1"` — diagnosis: `INTENTIONAL_CRASH`.*

---

**Step 5 — Restarting the service:**

<img src="./assets/checking_restart.png" alt="restart and verification" width="700"/>

*Pod deleted. Kubernetes recreates it automatically. Claude verifies recovery.*

---

**Full mock pipeline demo (no cluster needed):**

<img src="./assets/demo_terminal.gif" alt="mock pipeline demo" width="700"/>

*6-step pipeline: list → status → logs → describe → security demo → audit log. Zero API credits required.*

---

### What Makes This Different

Most "AI for DevOps" tools are chatbots with a `kubectl` wrapper in front. This is not that.

| Feature | MCP Infra Operator | Typical AI DevOps tool |
|---|---|---|
| Native MCP protocol (not a wrapper) | ✅ | ❌ |
| Token-scoped auth per individual tool | ✅ | ❌ |
| Namespace sandbox + path traversal protection | ✅ | ❌ |
| Immutable append-only audit log | ✅ | ❌ |
| Dual transport (stdio Claude Desktop + HTTP agents) | ✅ | ❌ |
| Framework-agnostic (CrewAI + LangChain same server) | ✅ | ❌ |
| Claude Desktop live connection validated | ✅ | ❌ |
| 40 automated tests | ✅ | Rare |
| Root cause detection (not just restart) | ✅ | Partial |

---

### Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                  KUBERNETES CLUSTER (Minikube)                    │
│                                                                    │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐         │
│  │  Pod: web-app │  │  Pod: worker  │  │  Pod: cache   │         │
│  │  CrashLoop ❌  │  │  Running ✅   │  │  Running ✅   │         │
│  └───────┬───────┘  └───────────────┘  └───────────────┘         │
│          │ Prometheus scrapes + alerts                            │
└──────────┼─────────────────────────────────────────────────────────┘
           │ webhook POST
           ▼
┌─────────────────────────────────────────────────────────────────┐
│                    MCP SERVER (FastMCP)                          │
│                                                                   │
│  Tools:                         Security:                        │
│  ├── list_pods          READ    ├── Token-scoped auth per tool   │
│  ├── get_pod_status     READ    ├── Namespace allowlist          │
│  ├── read_logs          READ    │   (path traversal protection)  │
│  ├── describe_deployment READ   └── Immutable audit log          │
│  └── restart_service    WRITE                                    │
│                                                                   │
│  Transports:                                                     │
│  ├── stdio  → Claude Desktop (direct connection)                 │
│  └── HTTP   → Python agent client (CrewAI / LangChain)          │
└────────────┬──────────────────────────┬──────────────────────────┘
             │                          │
             ▼                          ▼
   ┌──────────────────┐      ┌──────────────────────┐
   │  Claude Desktop  │      │  Python Agent Client  │
   │  Manual demo     │      │  CrewAI OR LangChain  │
   └──────────────────┘      └──────────┬────────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │   Decision Engine    │
                              │  1. list_pods        │
                              │  2. read_logs        │
                              │  3. get_pod_status   │
                              │  4. describe_deploy  │
                              │  5. restart_service  │
                              └─────────────────────┘
```

---

### The 5 MCP Tools

| Tool | Scope | What it does |
|---|---|---|
| `list_pods` | READ | Lists all pods with status, restart count, health — auto-identifies CrashLoopBackOff |
| `get_pod_status` | READ | Detailed pod status: containers, conditions, restart count, auto-diagnosis |
| `read_logs` | READ | Reads pod logs including crashed containers (previous container support) |
| `describe_deployment` | READ | Full deployment spec: image, command, env vars, probes, resource limits — detects `exit 1` |
| `restart_service` | WRITE | Deletes pod (Kubernetes recreates via ReplicaSet) — requires `confirm=True` |

---

### 3-Layer Security Architecture

Every tool call passes through three independent security layers before touching the cluster.

**Layer 1 — Token-Scoped Authentication**
Each token carries a scope: `read`, `write`, or `admin`. A read-only token cannot call `restart_service` — the rejection happens at the auth layer, not the tool layer. Tokens are hashed and stored with per-namespace permissions.

**Layer 2 — Namespace Sandbox**
Every namespace parameter is validated against an allowlist and sanitized for path traversal characters (`..`, `/`, `;`, `|`, `&`, `$`). An agent cannot be manipulated into accessing `../kube-system` even if its prompt is injected.

**Layer 3 — Immutable Audit Log**
Every tool call — success or failure — is appended to a `.jsonl` file in append-only mode. No modification. No deletion. Every action is permanently traceable with timestamp, tool name, namespace, token ID, and result.

---

### The Challenges We Solved

Building this system was not straightforward. Here are the real engineering problems we worked through.

**MCP dual-transport on Windows.** Claude Desktop (Microsoft Store version) reads its config from `AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\` — not the standard `AppData\Roaming\Claude\`. Finding and writing to the right config path required a full diagnostic process.

**LangChain API migration.** `AgentExecutor` and `create_tool_calling_agent` were removed from `langchain.agents` in v0.2+. The solution was migrating to `langgraph.prebuilt.create_react_agent` — a more modern and reliable pattern.

**Token scope enforcement.** Designing a token system where scope is enforced per tool — not globally — required careful mapping of every tool to its minimum required scope, validated by 8 automated test cases.

**Mock testing without a live cluster.** All 40 tests run without Minikube. We patched the Kubernetes client at the tool level using `unittest.mock`, allowing full security and behavior validation in any environment.

---

### Project Structure

```
mcp-infra-operator/
│
├── src/
│   ├── mcp_server/
│   │   ├── server.py                ← MCP server (stdio + HTTP dual transport)
│   │   ├── k8s_client.py            ← Kubernetes API wrapper
│   │   ├── tools/
│   │   │   ├── list_pods.py
│   │   │   ├── get_pod_status.py
│   │   │   ├── read_logs.py
│   │   │   ├── describe_deployment.py
│   │   │   └── restart_service.py
│   │   └── security/
│   │       ├── auth.py              ← Token-scoped authentication
│   │       ├── sandbox.py           ← Namespace allowlist + path traversal
│   │       └── audit_log.py         ← Immutable append-only audit log
│   │
│   ├── agents/
│   │   ├── crewai_agent.py          ← CrewAI autonomous remediation
│   │   └── langchain_agent.py       ← LangChain + LangGraph remediation
│   │
│   ├── app.py                       ← Entry point
│   └── config.py                    ← Centralized config via .env
│
├── k8s/manifests/                   ← Kubernetes demo pods
├── assets/                          ← Screenshots and GIFs
├── tests/
│   ├── test_security.py             ← 20 security tests
│   └── test_mcp_tools.py            ← 20 tool tests with K8s mocks
│
├── scripts/
│   └── run_mock.py                  ← Full pipeline demo (no cluster needed)
│
├── docs/
│   └── QUICKSTART.md                ← 5-minute setup guide
│
├── claude_desktop_config.json       ← Claude Desktop MCP connection config
├── .env.example
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml
```

---

### Quickstart

**Prerequisites:** Python 3.11+, Docker Desktop, Minikube, Claude Desktop

```bash
# 1. Clone
git clone https://github.com/MozaarAI-Agentic/Project3-MCP-Infra-Operator.git
cd Project3-MCP-Infra-Operator

# 2. Environment
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Config
cp .env.example .env
# Edit .env → add ANTHROPIC_API_KEY and MCP_MASTER_TOKEN

# 4. Dry-run (no cluster, no API credits)
python src/app.py --mode dry-run

# 5. Mock demo (full pipeline, no cluster, no API credits)
python scripts/run_mock.py

# 6. Start Minikube and deploy demo pods
minikube start --driver=docker --memory=4096 --cpus=2
kubectl apply -f k8s/manifests/

# 7. Connect Claude Desktop
# Windows: copy claude_desktop_config.json to:
# %APPDATA%\Claude\claude_desktop_config.json
# Restart Claude Desktop → Settings → Developer → mcp-infra-operator ● running

# 8. Full autonomous remediation
python src/app.py --mode crewai      # CrewAI agent
python src/app.py --mode langchain   # LangChain + LangGraph agent
```

---

### Tests

```bash
pytest tests/ -v                          # Full suite (40 tests)
pytest tests/test_security.py -v         # Security layer only
pytest tests/test_mcp_tools.py -v        # MCP tools only
```

| Category | Tests | What is validated |
|---|---|---|
| Token auth | 8 | Master/readonly/invalid tokens, scope enforcement, namespace restrictions |
| Namespace sandbox | 7 | Allowlist, path traversal, injection characters |
| Audit log | 5 | Append-only, retrievable, violation logging |
| MCP tools | 20 | Happy path + security rejection for all 5 tools |

---

### Configuration

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Required for LLM agents |
| `MCP_MASTER_TOKEN` | — | Master token for MCP server auth |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Claude model |
| `ALLOWED_NAMESPACES` | `default,monitoring` | Kubernetes namespace allowlist |
| `MAX_REMEDIATION_STEPS` | `5` | Max agent steps (token budget protection) |
| `MCP_SERVER_PORT` | `8000` | HTTP transport port |

---

### Tech Stack

| Layer | Technology | Why |
|---|---|---|
| MCP Protocol | Anthropic MCP SDK | Standard agentic infrastructure protocol (2026) |
| LLM Backend | Claude Sonnet 4.6 | Best instruction-following for DevOps reasoning |
| Agent Framework A | CrewAI | Role-based autonomous agents |
| Agent Framework B | LangChain + LangGraph | ReAct agent pattern |
| Kubernetes | kubernetes-python | Official K8s Python client |
| HTTP | FastAPI + httpx | MCP HTTP transport layer |
| Containerization | Docker + Minikube | Local K8s cluster for demo |
| Testing | pytest + unittest.mock | 40 tests, zero cluster dependency |

---

### Known Limitations

**1. Single-node Minikube** — production requires a real K8s cluster with proper RBAC.

**2. In-memory token registry** — production would use HashiCorp Vault or Kubernetes Secrets.

**3. No real Prometheus Alertmanager** — the webhook receiver is scaffolded but not wired.

**4. Pod deletion as restart** — a more sophisticated approach would use rolling restarts via the Deployment API.

**5. Docker Hub connectivity** — image pulls may timeout on slow connections. CI validates on stable infrastructure.

**6. Single-cluster scope** — multi-cluster remediation is on the roadmap.

---

### Future Improvements

**Short term (0–3 months)**
- [ ] Real Prometheus Alertmanager webhook integration
- [ ] Langfuse observability — trace every agent tool call
- [ ] Slack/PagerDuty notification on remediation outcome
- [ ] RBAC-based auth replacing in-memory token registry

**Medium term (3–6 months)**
- [ ] Multi-cluster support
- [ ] Horizontal Pod Autoscaler integration (scale instead of restart)
- [ ] Remediation playbook system — custom rules per deployment
- [ ] REST API for ITSM integration
- [ ] Streamlit dashboard for real-time visualization

**Long term (6–12 months)**
- [ ] Fine-tuned model on Kubernetes incident corpus (LoRA)
- [ ] Predictive anomaly detection — intervene before the crash
- [ ] Multi-cloud support (EKS, GKE, AKS)
- [ ] SOC2 / ISO 27001 compatible audit reporting

---

### Why This Project Exists

> *"The hardest problem in autonomous infrastructure is not making the agent smart — it's making it safe. An agent that can restart your pods can also restart the wrong pods. Security layers, scope enforcement, and audit trails are not optional extras. They are the foundation."*
>
> — Bobby Mozaar, AI Systems Architect

The Model Context Protocol was adopted by Anthropic, OpenAI, Google, and Microsoft in 2025-2026. Engineers who understand MCP at the transport and security layer — not just the API wrapper level — are building the next generation of autonomous infrastructure.

This is Project 3 in an ongoing portfolio of production-grade agentic systems. Projects 1 and 2 are live at [MozaarAI-Agentic](https://github.com/MozaarAI-Agentic).

---

### Author

**Bobby Mozaar** — AI Systems Architect · Founder, BigIcks Consulting · Cameroon 🇨🇲

> Institutional AI systems for real-world infrastructure. QUALNET (7-agent telecom QoS system, ~4B FCFA), PICTEL (5-agent consumer protection platform, ~2.5B FCFA) — both deployed for ART Cameroun.

- 📧 [smozaar@gmail.com](mailto:smozaar@gmail.com)
- 🔗 GitHub: [@MozaarAI-Agentic](https://github.com/MozaarAI-Agentic)
- 📱 +237 673 687 079

---

### License

MIT License — see [LICENSE](./LICENSE)

---
---

## Version Française

### Le Problème que Toute Équipe Platform Connaît

3h du matin. PagerDuty se déclenche. Un pod est en CrashLoopBackOff avec 99 redémarrages.

L'ingénieur d'astreinte ouvre un terminal. Lance `kubectl get pods`. Puis `kubectl logs`. Puis `kubectl describe deployment`. Parcourt des murs de YAML. Identifie la root cause. Redémarre le pod. Retourne se coucher 45 minutes plus tard — épuisé, avec pour seul résultat un ticket fermé.

Ce cycle de 45 minutes se répète des centaines de fois par an. Les commandes sont toujours les mêmes. Le raisonnement est toujours le même. La seule chose qui change, c'est le degré de fatigue de l'ingénieur quand ça arrive.

**MCP Infra Operator automatise ce cycle entièrement.**

Un agent autonome — connecté à ton cluster via le Model Context Protocol — détecte le crash, lit les logs, décrit le deployment, identifie la root cause, et soit résout le problème, soit produit un rapport d'incident structuré. Aucune intervention humaine pour les 80 premiers pourcents des incidents.

---

### Impact & Fiabilité

Ce projet n'est pas un proof-of-concept. Chaque décision architecturale a été prise avec la fiabilité production en tête.

**La sécurité d'abord, toujours.** Trois couches de sécurité indépendantes protègent chaque appel de tool : authentification token-scoped, sandbox namespace avec protection contre le path traversal, et un audit log immuable append-only.

**Protection du budget de tokens.** L'agent ne tourne pas indéfiniment. Les étapes de remédiation maximales sont configurables et appliquées. Si l'agent se bloque, il s'arrête et rapporte.

**Agnosticisme de framework.** Le serveur MCP est une infrastructure. CrewAI et LangChain se connectent au même serveur, utilisent les mêmes tools, et produisent les mêmes résultats.

**40 tests automatisés.** Couches de sécurité, comportements des tools, réponses K8s mockées — tout est testé avant chaque push.

---

### Demo Live — Claude Desktop Connecté à Minikube

> Session réelle. Cluster réel. Diagnostic autonome réel.

**Étape 1 — Listage des pods et détection du crash :**

<img src="./assets/image_listPods.png" alt="list_pods résultat" width="700"/>

**Étape 2 — Lecture des logs du pod :**

<img src="./assets/read_logs.png" alt="read_logs résultat" width="700"/>

**Étape 3 — Statut détaillé du pod :**

<img src="./assets/get_pod_status.png" alt="get_pod_status résultat" width="700"/>

**Étape 4 — Root Cause Analysis :**

<img src="./assets/describe_web_app.gif" alt="describe_deployment demo live" width="700"/>

*Diagnostic : `INTENTIONAL_CRASH` — `sh -c "echo '...'; sleep 10; exit 1"`*

**Étape 5 — Redémarrage et vérification :**

<img src="./assets/checking_restart.png" alt="restart et vérification" width="700"/>

**Pipeline mock complet (sans cluster) :**

<img src="./assets/demo_terminal.gif" alt="demo mock terminal" width="700"/>

---

### Les Défis que Nous Avons Résolus

**Dual-transport MCP sur Windows.** Claude Desktop (version Microsoft Store) lit sa config depuis un chemin non-standard `AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\`. Le diagnostic et la résolution ont nécessité une investigation complète.

**Migration API LangChain v0.2+.** `AgentExecutor` et `create_tool_calling_agent` supprimés de `langchain.agents`. Solution : migration vers `langgraph.prebuilt.create_react_agent`.

**Enforcement du scope par token.** Mapping de chaque tool vers son scope minimum requis, validé par 8 cas de test automatisés.

**Tests sans cluster live.** 40 tests sans Minikube via `unittest.mock` au niveau du client Kubernetes.

---

### Quickstart

```bash
git clone https://github.com/MozaarAI-Agentic/Project3-MCP-Infra-Operator.git
cd Project3-MCP-Infra-Operator
python -m venv venv && .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env          # ajouter ANTHROPIC_API_KEY et MCP_MASTER_TOKEN
python src/app.py --mode dry-run
python scripts/run_mock.py
minikube start --driver=docker --memory=4096 --cpus=2
kubectl apply -f k8s/manifests/
python src/app.py --mode crewai
```

---

### Limitations Connues

**1. Minikube single-node** — en production : vrai cluster K8s avec RBAC.
**2. Registre de tokens en mémoire** — en production : HashiCorp Vault.
**3. Pas de Prometheus Alertmanager réel** — webhook receiver scaffoldé.
**4. restart_service supprime le pod** — rolling restart prévu dans le roadmap.
**5. Connectivité Docker Hub** — le CI valide le build sur infrastructure stable.
**6. Scope single-cluster** — multi-cluster dans le roadmap.

---

### Améliorations Futures

**Court terme (0–3 mois)**
- [ ] Intégration webhook Prometheus Alertmanager réelle
- [ ] Observabilité Langfuse
- [ ] Notification Slack/PagerDuty
- [ ] Auth RBAC

**Moyen terme (3–6 mois)**
- [ ] Support multi-cluster
- [ ] Intégration HPA
- [ ] Système de playbooks de remédiation
- [ ] Dashboard Streamlit

**Long terme (6–12 mois)**
- [ ] Modèle fine-tuné sur corpus incidents Kubernetes
- [ ] Détection d'anomalies prédictive
- [ ] Support multi-cloud (EKS, GKE, AKS)

---

### Pourquoi Ce Projet Existe

> *"Le problème le plus difficile en infrastructure autonome n'est pas de rendre l'agent intelligent — c'est de le rendre sûr. Les couches de sécurité, l'enforcement du scope, et les traces d'audit ne sont pas des extras optionnels. Ce sont le fondement."*
>
> — Bobby Mozaar, Architecte Systèmes IA

Ce projet est le Projet 3 d'un portfolio continu de systèmes agentiques production-grade construits pour des contextes institutionnels réels.

---

### Auteur

**Bobby Mozaar** — Architecte Systèmes IA · Fondateur, BigIcks Consulting · Cameroun 🇨🇲

- 📧 [smozaar@gmail.com](mailto:smozaar@gmail.com)
- 🔗 [@MozaarAI-Agentic](https://github.com/MozaarAI-Agentic)

---

### Licence

MIT License — voir [LICENSE](./LICENSE)

---

<!-- ══════════════════════════════════════════════════════════════
     GITHUB REPOSITORY TOPICS — Settings → Topics

     mcp
     model-context-protocol
     kubernetes
     agentic-ai
     claude-api
     anthropic
     crewai
     langchain
     langgraph
     devops-automation
     sre
     autonomous-agents
     python
     fastapi
     minikube
     security
     audit-log
     multi-agent
     llm
     infrastructure-automation
══════════════════════════════════════════════════════════════ -->
