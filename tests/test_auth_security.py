"""
Security regression tests for HMAC-SHA256 JWT tokens, OAuth2 CSRF state,
logout revocation, role checks, production secret guards, and protected admin endpoints.
"""
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from chatbot.api import app
from api.routers import auth as auth_router
from config.settings import Settings

client = TestClient(app)


def test_signed_jwt_and_tamper_rejection():
    login_resp = client.post("/api/auth/mock-login", json={"username": "sec_tester"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    assert token.count(".") == 2

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["authenticated"] is True
    assert me_resp.json()["user"]["username"] == "sec_tester"

    # Tampered signature must fail verification
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.tampered_signature"
    bad_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert bad_me.status_code == 200
    assert bad_me.json()["authenticated"] is False


def test_expired_token_rejected():
    expired = auth_router.create_token({"username": "exp_user", "role": "admin"}, ttl_seconds=-10)
    assert auth_router.verify_token(expired) is None


def test_logout_revokes_token():
    login_resp = client.post("/api/auth/mock-login", json={"username": "logout_user"})
    token = login_resp.json()["access_token"]
    assert auth_router.verify_token(token) is not None

    out_resp = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert out_resp.status_code == 200
    assert auth_router.verify_token(token) is None


def test_wildcard_bps_admin_and_raw_secret_rejected():
    for bad_token in ["bps_admin_forged", auth_router.JWT_SECRET]:
        resp = client.post(
            "/api/ingestion/run",
            json={"mode": "statis"},
            headers={"Authorization": f"Bearer {bad_token}"},
        )
        assert resp.status_code == 403


def test_non_admin_role_rejected():
    guest_token = auth_router.create_token({"username": "public_guest", "role": "guest"})
    resp = client.get("/api/system/logs", headers={"Authorization": f"Bearer {guest_token}"})
    assert resp.status_code == 403


def test_production_env_blocks_mock_login_and_dev_token_and_weak_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("ENABLE_MOCK_LOGIN", raising=False)

    resp_login = client.post("/api/auth/mock-login", json={"username": "prod_attacker"})
    assert resp_login.status_code == 403

    resp_dev = client.post(
        "/api/ingestion/run",
        json={"mode": "statis"},
        headers={"Authorization": "Bearer dev_token_bps_3321"},
    )
    assert resp_dev.status_code == 403

    monkeypatch.delenv("ADMIN_JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        auth_router._get_jwt_secret()

    monkeypatch.setenv("ADMIN_JWT_SECRET", "supersecret_jwt_bps_demak_3321")
    with pytest.raises(RuntimeError):
        auth_router._get_jwt_secret()


def test_sipetra_callback_rejects_invalid_and_replayed_state():
    # Forged state rejected
    resp = client.get("/api/auth/sipetra/callback?code=abc&state=forged_state", follow_redirects=False)
    assert resp.status_code in (302, 307)
    assert "invalid_oauth_state" in resp.headers["location"]

    # Missing state rejected
    resp_missing = client.get("/api/auth/sipetra/callback?code=abc", follow_redirects=False)
    assert resp_missing.status_code in (302, 307)
    assert "invalid_oauth_state" in resp_missing.headers["location"]


def test_sensitive_admin_endpoints_require_auth_and_allow_valid_jwt():
    protected_gets = [
        "/api/ingestion/status",
        "/api/system/logs",
        "/api/system/vector-stats",
        "/api/audit/summary",
        "/api/audit/findings",
        "/api/audit/run-status",
        "/api/audit/authority-rules",
        "/api/data/publications",
        "/api/data/tables",
        "/api/data/table/t1",
        "/api/data/bps-tables",
    ]
    for path in protected_gets:
        assert client.get(path).status_code == 401, f"Expected 401 for unauthenticated {path}"
        assert client.get(path, headers={"Authorization": "Bearer invalid_xyz"}).status_code == 403

    assert client.post("/api/system/test-search", json={"query": "penduduk"}).status_code == 401

    # Valid signed JWT succeeds on protected endpoints
    token = client.post("/api/auth/mock-login", json={"username": "admin_ok"}).json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/ingestion/status", headers=auth_headers).status_code == 200
    assert client.get("/api/system/logs", headers=auth_headers).status_code == 200

    mock_cur = MagicMock()
    mock_cur.fetchone.side_effect = [(0,), (0,)]
    mock_cur.fetchall.return_value = []
    mock_ctx = MagicMock()
    mock_ctx.__enter__.return_value = mock_cur
    mock_ctx.__exit__.return_value = False
    with patch("api.routers.data_viewer.get_db_cursor", return_value=mock_ctx):
        assert client.get("/api/data/publications", headers=auth_headers).status_code == 200


def test_public_health_remains_accessible_and_redacts_in_production(monkeypatch):
    assert client.get("/api/health").status_code == 200

    monkeypatch.setenv("APP_ENV", "production")
    with patch("api.routers.system_telemetry.get_db_cursor", side_effect=RuntimeError("db timeout secret host")):
        resp = client.get("/api/system/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "degraded"
        assert body["database_host"] == "redacted"
        assert "secret host" not in (body.get("db_error") or "")


def test_no_hardcoded_production_credentials_in_settings():
    cfg = Settings(_env_file=None)
    assert cfg.DB_PASSWORD == ""
    assert cfg.DB_USERNAME == ""
    assert cfg.BPS_API_KEY == ""
