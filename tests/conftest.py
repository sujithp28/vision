"""Shared pytest configuration.

The v1 application reads settings at import time, so the test environment
must be configured before anything from ``visionforgeai`` is imported.
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Deterministic, offline test configuration.
os.environ["ENVIRONMENT"] = "test"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_API_KEY"] = "test-key-not-used"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
# Starlette's TestClient sends "Host: testserver".
os.environ["VISIONFORGE_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef0123456789")
