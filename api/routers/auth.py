"""
Authentication and SIPETRA SSO (OAuth2) Router for BPS Demak Admin Portal.
Supports both official SIPETRA SSO and local development mock-login.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
from typing import Dict, Any, Optional, Set
import httpx
from fastapi import APIRouter, Header, HTTPException, Query, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["Authentication & SSO"])

# Secret key for HMAC-SHA256 JWT token signing (never use static production fallback)
_INSECURE_PLACEHOLDER_SECRET = "supersecret_jwt_bps_demak_3321"
_EPHEMERAL_DEV_SECRET = secrets.token_hex(32)
JWT_SECRET = os.getenv("ADMIN_JWT_SECRET", "").strip() or _EPHEMERAL_DEV_SECRET
TOKEN_TTL_SECONDS = int(os.getenv("ADMIN_TOKEN_TTL_SECONDS", "86400"))


def _get_jwt_secret() -> str:
    """Returns configured signing secret; fails fast in production if unset or placeholder."""
    app_env = os.getenv("APP_ENV", os.getenv("ENV", "development")).strip().lower()
    secret = os.getenv("ADMIN_JWT_SECRET", "").strip()
    if app_env == "production":
        if not secret or secret == _INSECURE_PLACEHOLDER_SECRET:
            raise RuntimeError("ADMIN_JWT_SECRET must be set to a strong secret in production.")
        return secret
    return secret or _EPHEMERAL_DEV_SECRET
SIPETRA_CLIENT_ID = os.getenv("SIPETRA_CLIENT_ID", "")
SIPETRA_CLIENT_SECRET = os.getenv("SIPETRA_CLIENT_SECRET", "")
SIPETRA_REDIRECT_URI = os.getenv("SIPETRA_REDIRECT_URI", "http://localhost:8000/api/auth/sipetra/callback")
SIPETRA_BASE_URL = os.getenv("SIPETRA_BASE_URL", "https://bpsdemak.com").rstrip("/")
DEFAULT_SCOPES = "identity_pegawai:read employee:read contact:read roles:read"

# In-memory session, revocation, and OAuth2 CSRF state stores
_ACTIVE_SESSIONS: Dict[str, Dict[str, Any]] = {}
_REVOKED_JTIS: Set[str] = set()
_OAUTH_STATES: Dict[str, float] = {}


def is_dev_auth_enabled() -> bool:
    """Dev/mock auth is allowed only outside production unless explicitly enabled."""
    app_env = os.getenv("APP_ENV", os.getenv("ENV", "development")).strip().lower()
    if app_env == "production":
        return os.getenv("ENABLE_MOCK_LOGIN", "false").strip().lower() == "true"
    return os.getenv("ENABLE_MOCK_LOGIN", "true").strip().lower() != "false"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


class MockLoginRequest(BaseModel):
    username: str
    name: Optional[str] = "Admin BPS Demak"
    nip: Optional[str] = "199001012015011001"
    role: Optional[str] = "admin"


def create_token(user_payload: Dict[str, Any], ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    """Generates an HMAC-SHA256 signed JWT bearer token with expiry and revocation ID."""
    now = int(time.time())
    jti = secrets.token_hex(16)
    claims = {
        **user_payload,
        "iat": now,
        "exp": now + ttl_seconds,
        "jti": jti,
    }
    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(claims, separators=(",", ":"), default=str).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(_get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"
    _ACTIVE_SESSIONS[token] = claims
    return token


def verify_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Validates HMAC-SHA256 JWT signature, expiry, and revocation status."""
    if not token:
        return None
    clean_token = token.replace("Bearer ", "").strip()
    parts = clean_token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts
    try:
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(_get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if not isinstance(claims, dict):
            return None
        exp = claims.get("exp")
        if exp is None or time.time() >= float(exp):
            _ACTIVE_SESSIONS.pop(clean_token, None)
            return None
        jti = claims.get("jti")
        if jti and jti in _REVOKED_JTIS:
            return None
        return claims
    except Exception:
        return None


@router.get("/me")
def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Returns currently authenticated user profile or guest status."""
    user = verify_token(authorization)
    if user:
        return {
            "authenticated": True,
            "user": user
        }
    return {
        "authenticated": False,
        "user": None
    }


@router.post("/mock-login")
def mock_login(req: MockLoginRequest) -> Dict[str, Any]:
    """Provides local development login when SIPETRA SSO credentials are not yet configured."""
    if not is_dev_auth_enabled():
        raise HTTPException(
            status_code=403,
            detail="Mock login dinonaktifkan pada environment production."
        )
    user_payload = {
        "id": "mock_admin_1",
        "username": req.username,
        "name": req.name,
        "nip": req.nip,
        "role": req.role,
        "email": f"{req.username}@bps.go.id",
        "source": "mock_login"
    }
    token = create_token(user_payload)
    return {
        "status": "success",
        "access_token": token,
        "token_type": "bearer",
        "user": user_payload
    }


@router.get("/sipetra/redirect")
def sipetra_redirect(client_redirect: Optional[str] = None):
    """
    Builds SIPETRA OAuth2 authorization URL and redirects user.
    If called via API, returns auth_url. If in browser navigation, performs 302 redirect.
    """
    state = secrets.token_urlsafe(24)
    now = time.time()
    # Prune expired states and store new CSRF state (10-minute TTL)
    for k in [k for k, exp in _OAUTH_STATES.items() if exp <= now]:
        _OAUTH_STATES.pop(k, None)
    _OAUTH_STATES[state] = now + 600
    params = {
        "client_id": SIPETRA_CLIENT_ID or "unconfigured_client_id",
        "redirect_uri": SIPETRA_REDIRECT_URI,
        "response_type": "code",
        "scope": DEFAULT_SCOPES,
        "state": state
    }
    query_str = urllib.parse.urlencode(params)
    auth_url = f"{SIPETRA_BASE_URL}/oauth/authorize?{query_str}"

    return {
        "status": "success",
        "auth_url": auth_url,
        "client_id": SIPETRA_CLIENT_ID or "BELUM_DIKONFIGURASI",
        "redirect_uri": SIPETRA_REDIRECT_URI
    }


@router.get("/sipetra/callback")
@router.get("/callback")
def sipetra_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None
):
    """
    Handles OAuth2 callback from SIPETRA (bpsdemak.com).
    Exchanges code for access token, fetches employee profile, and redirects to frontend.
    """
    if error or not code:
        return RedirectResponse(url="/admin/login?error=sso_cancelled")

    expected_exp = _OAUTH_STATES.pop(state or "", None)
    if expected_exp is None or expected_exp < time.time():
        return RedirectResponse(url="/admin/login?error=invalid_oauth_state")

    try:
        # 1. Exchange code for access token using form-urlencoded (RFC 6749 compliant)
        token_url = f"{SIPETRA_BASE_URL}/oauth/token"
        token_payload = {
            "grant_type": "authorization_code",
            "client_id": SIPETRA_CLIENT_ID,
            "client_secret": SIPETRA_CLIENT_SECRET,
            "redirect_uri": SIPETRA_REDIRECT_URI,
            "code": code
        }
        with httpx.Client(timeout=15.0) as client:
            token_resp = client.post(
                token_url,
                data=token_payload,
                headers={"Accept": "application/json"}
            )
            token_data = token_resp.json()
            access_token = token_data.get("access_token")

            if not access_token:
                error_msg = token_data.get("error_description") or token_data.get("error") or "token_exchange_failed"
                return RedirectResponse(url=f"/admin/login?error={urllib.parse.quote(error_msg)}")

            # 2. Fetch user profile from SIPETRA API
            user_url = f"{SIPETRA_BASE_URL}/api/user"
            user_resp = client.get(
                user_url,
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
            )
            sso_user = user_resp.json()

        # 3. Create local session token
        local_user = {
            "id": sso_user.get("id"),
            "username": sso_user.get("email") or sso_user.get("name"),
            "name": sso_user.get("name"),
            "email": sso_user.get("email"),
            "nip": sso_user.get("nip"),
            "jabatan": sso_user.get("jabatan"),
            "avatar": sso_user.get("avatar"),
            "role": "admin",
            "source": "sipetra_sso"
        }
        session_token = create_token(local_user)

        # 4. Redirect to Frontend Admin Dashboard (relative URL)
        frontend_dest = f"/admin/ingestion?token={session_token}"
        return RedirectResponse(url=frontend_dest)

    except Exception as ex:
        return RedirectResponse(url=f"/admin/login?error={urllib.parse.quote(str(ex))}")


@router.post("/logout")
def logout(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Clears active session token and revokes its JWT jti."""
    if authorization:
        clean_token = authorization.replace("Bearer ", "").strip()
        claims = verify_token(clean_token)
        if claims and claims.get("jti"):
            _REVOKED_JTIS.add(claims["jti"])
        _ACTIVE_SESSIONS.pop(clean_token, None)
    return {"status": "success", "message": "Berhasil logout dari sistem"}
