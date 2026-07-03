"""
MCP Infra Operator - Test Fixtures
Fixtures partagees entre test_security.py et test_mcp_tools.py
"""

import os
import pytest

# Configure l environnement de test avant tout import
os.environ.setdefault("MCP_MASTER_TOKEN", "test-master-token-2026")
os.environ.setdefault("ALLOWED_NAMESPACES", "default,monitoring")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")
os.environ.setdefault("OUTPUT_DIR", "./output/tests")


@pytest.fixture(scope="session", autouse=True)
def setup_tokens():
    """Initialise les tokens de securite pour tous les tests."""
    from src.mcp_server.security.auth import init_default_tokens
    init_default_tokens()


@pytest.fixture
def master_token():
    """Token admin avec tous les droits."""
    return os.environ["MCP_MASTER_TOKEN"]


@pytest.fixture
def readonly_token():
    """Token read-only - ne peut pas appeler restart_service."""
    return os.environ["MCP_MASTER_TOKEN"] + "-readonly"


@pytest.fixture
def invalid_token():
    """Token inexistant - doit etre rejete."""
    return "invalid-token-xyz-000"


@pytest.fixture
def allowed_namespace():
    """Namespace autorise dans ALLOWED_NAMESPACES."""
    return "default"


@pytest.fixture
def forbidden_namespace():
    """Namespace hors perimetre - doit etre bloque."""
    return "kube-system"


@pytest.fixture
def malicious_namespace():
    """Tentative de path traversal - doit etre bloque."""
    return "../kube-system"
