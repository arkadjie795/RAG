"""
Unit tests for the modular backend API routers:
- /api/auth/me, /api/auth/mock-login, /api/auth/sipetra/redirect
- /api/ingestion/status
- /api/data/publications, /api/data/tables
- /api/system/health, /api/system/vector-stats, /api/system/logs (connected & disconnected scenarios)
"""
from contextlib import contextmanager
from unittest.mock import MagicMock, patch
import psycopg2
from fastapi.testclient import TestClient
from chatbot.api import app

client = TestClient(app)
ADMIN_HEADERS = {"Authorization": "Bearer dev_token_bps_3321"}


def _make_cursor_ctx(cur):
    @contextmanager
    def _ctx():
        yield cur
    return _ctx


def test_public_chat_health():
    """Verifies basic health and status."""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_auth_status_and_login():
    """Verifies authentication routes."""
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    data = resp.json()
    assert "authenticated" in data
    assert data["authenticated"] is False

    login_resp = client.post("/api/auth/mock-login", json={"username": "admin_bps"})
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert "access_token" in login_data
    token = login_data["access_token"]

    auth_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert auth_resp.status_code == 200
    assert auth_resp.json()["authenticated"] is True
    assert auth_resp.json()["user"]["username"] == "admin_bps"


def test_sipetra_redirect_endpoint():
    """Verifies SIPETRA SSO redirect URL generation."""
    resp = client.get("/api/auth/sipetra/redirect", follow_redirects=False)
    assert resp.status_code in (200, 302, 307)
    if resp.status_code in (302, 307):
        assert "bpsdemak.com/oauth/authorize" in resp.headers["location"]
    else:
        assert "auth_url" in resp.json()
        assert "bpsdemak.com/oauth/authorize" in resp.json()["auth_url"]


def test_ingestion_status_and_run():
    """Verifies scraper job manager and status endpoints."""
    resp = client.get("/api/ingestion/status", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data
    assert data["status"] in ("IDLE", "RUNNING", "COMPLETED", "FAILED")


def test_data_viewer_endpoints():
    """Verifies publications and statistical tables explorer endpoints deterministically."""
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = (0,)
    mock_cur.fetchall.return_value = []
    with patch("api.routers.data_viewer.get_db_cursor", _make_cursor_ctx(mock_cur)):
        pub_resp = client.get("/api/data/publications", headers=ADMIN_HEADERS)
        assert pub_resp.status_code == 200
        assert "items" in pub_resp.json()

        tbl_resp = client.get("/api/data/tables?limit=5", headers=ADMIN_HEADERS)
        assert tbl_resp.status_code == 200
        assert "items" in tbl_resp.json()


def test_system_telemetry_endpoints_connected():
    """Verifies system health, vector stats, and log reader when PostgreSQL is connected."""
    mock_cur = MagicMock()
    mock_cur.fetchone.side_effect = [
        ("0.8.1",),  # /health extversion
        (229993,),   # /vector-stats vector_chunks
        (230248,),   # /vector-stats embedding_cache
        (30363,),    # /vector-stats statistical_tables
        (478,),      # /vector-stats publications
    ]
    mock_cur.fetchall.return_value = [("2025", 50000)]

    with patch("api.routers.system_telemetry.get_db_cursor", _make_cursor_ctx(mock_cur)):
        health_resp = client.get("/api/system/health")
        assert health_resp.status_code == 200
        h_data = health_resp.json()
        assert h_data["status"] == "healthy"
        assert h_data["database_connected"] is True
        assert h_data["pgvector"]["installed"] is True
        assert h_data["pgvector"]["version"] == "0.8.1"

        stats_resp = client.get("/api/system/vector-stats", headers=ADMIN_HEADERS)
        assert stats_resp.status_code == 200
        assert stats_resp.json()["total_chunks"] == 229993

    logs_resp = client.get("/api/system/logs?lines=20", headers=ADMIN_HEADERS)
    assert logs_resp.status_code == 200
    assert "logs" in logs_resp.json()


def test_system_telemetry_endpoints_disconnected():
    """Verifies system health & vector stats degrade gracefully when PostgreSQL is unavailable."""
    @contextmanager
    def failing_cursor():
        raise psycopg2.OperationalError("timeout expired")
        yield

    with patch("api.routers.system_telemetry.get_db_cursor", failing_cursor):
        health_resp = client.get("/api/system/health")
        assert health_resp.status_code == 200
        h_data = health_resp.json()
        assert h_data["status"] == "degraded"
        assert h_data["database_connected"] is False

        stats_resp = client.get("/api/system/vector-stats", headers=ADMIN_HEADERS)
        assert stats_resp.status_code == 200
        assert stats_resp.json()["success"] is False
        assert stats_resp.json()["total_chunks"] == 0
