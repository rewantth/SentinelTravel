"""Shared test fixtures.

The database path is redirected to a throwaway file before any backend module
is imported, so tests never touch a real sentineltravel.db.
"""

from __future__ import annotations

import os
import tempfile

# Must run before `backend.database` is imported anywhere, because DB_PATH is
# resolved at import time.
_TMP_DB = os.path.join(tempfile.mkdtemp(prefix="sentineltravel-test-"), "test.db")
os.environ["SENTINELTRAVEL_DB"] = _TMP_DB

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client():
    """A TestClient that runs the app lifespan (creates the schema)."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def seeded_client(client):
    """A client with one full round of synthetic data and detection applied."""
    response = client.post("/generate-sample-data")
    assert response.status_code == 200
    return client
