# Quickstart - MCP Infra Operator

Get the MCP server connected to Claude Desktop in under 5 minutes.

## Prerequisites
- Python 3.11+
- Docker Desktop (running)
- Minikube
- Claude Desktop
- Anthropic API key

## 1. Clone and install
git clone https://github.com/MozaarAI-Agentic/Project3-MCP-Infra-Operator.git
cd Project3-MCP-Infra-Operator
python -m venv venv
pip install -r requirements.txt

## 2. Configure
cp .env.example .env
Set ANTHROPIC_API_KEY and MCP_MASTER_TOKEN in .env

## 3. Validate (no cluster needed)
python src/app.py --mode dry-run
python scripts/run_mock.py

## 4. Start Kubernetes
minikube start --driver=docker --memory=4096 --cpus=2
kubectl apply -f k8s/manifests/
kubectl get pods

## 5. Connect Claude Desktop
Copy claude_desktop_config.json to:
Windows : %APPDATA%\Claude\claude_desktop_config.json
macOS   : ~/Library/Application Support/Claude/claude_desktop_config.json
Restart Claude Desktop -> Settings -> Developer -> mcp-infra-operator running

## 6. Test in Claude Desktop
Type: List all pods in the default namespace. Use token YOUR_TOKEN_HERE.

## 7. Run autonomous remediation
python src/app.py --mode crewai
python src/app.py --mode langchain

## Troubleshooting

MCP server not showing in Claude Desktop:
- Check config file path for your OS
- Restart Claude Desktop completely
- Verify claude_desktop_config.json is valid JSON

Minikube connection refused:
- Ensure Docker Desktop is running
- Run minikube status
- Run kubectl get nodes

API key error:
- Check ANTHROPIC_API_KEY in .env
- Check credits at console.anthropic.com/billing
