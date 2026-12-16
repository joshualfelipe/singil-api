import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from config import settings
from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from error_handlers import register_error_handlers
from handler import auth_handler

PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())
USER_ID = str(uuid4())

app = FastAPI()
register_error_handlers(app)


@app.get("/protected")
def protected(user: CurrentUser = Depends(get_current_user)):
    return {"user_id": str(user.user_id), "name": user.name}


client = TestClient(app, raise_server_exceptions=False)


class FakeJwksClient:
    """Stands in for Supabase's JWKS endpoint; always serves PRIVATE_KEY's public key."""

    def get_signing_key_from_jwt(self, token):
        return type("SigningKey", (), {"key": PRIVATE_KEY.public_key()})()


@pytest.fixture(autouse=True)
def supabase_jwks(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://test.supabase.co")
    monkeypatch.setattr(auth_handler, "_jwks_client", lambda url: FakeJwksClient())


def make_token(key=PRIVATE_KEY, **overrides) -> str:
    claims = {
        "sub": USER_ID,
        "email": "ana@example.com",
        "aud": "authenticated",
        "iss": "https://test.supabase.co/auth/v1",
        "exp": int(time.time()) + 3600,
        "user_metadata": {"full_name": "Ana Cruz"},
    }
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="ES256")


def get_protected(token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get("/protected", headers=headers)


def test_valid_token_returns_the_user():
    response = get_protected(make_token())

    assert response.status_code == 200
    assert response.json() == {"user_id": USER_ID, "name": "Ana Cruz"}


def test_missing_token_is_401():
    assert get_protected(None).status_code == 401


def test_garbage_token_is_401():
    response = get_protected("not-a-jwt")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_expired_token_is_401():
    response = get_protected(make_token(exp=int(time.time()) - 10))

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Token has expired."


def test_token_signed_with_another_key_is_401():
    assert get_protected(make_token(key=OTHER_KEY)).status_code == 401


def test_hs256_token_is_rejected():
    token = jwt.encode(
        {"sub": USER_ID, "aud": "authenticated", "exp": int(time.time()) + 3600},
        "x" * 40,
        algorithm="HS256",
    )

    assert get_protected(token).status_code == 401


def test_wrong_audience_is_401():
    assert get_protected(make_token(aud="anon")).status_code == 401


def test_token_from_another_project_is_401():
    assert (
        get_protected(make_token(iss="https://other.supabase.co/auth/v1")).status_code
        == 401
    )


def test_token_without_email_is_401():
    assert get_protected(make_token(email=None)).status_code == 401


def test_missing_supabase_url_is_500_not_accepted(monkeypatch):
    token = make_token()
    monkeypatch.setattr(settings, "SUPABASE_URL", "")

    response = get_protected(token)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "AUTH_NOT_CONFIGURED"


def test_unreachable_jwks_is_503(monkeypatch):
    def unreachable(url):
        raise jwt.PyJWKClientConnectionError("down")

    monkeypatch.setattr(auth_handler, "_jwks_client", unreachable)

    response = get_protected(make_token())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AUTH_UNAVAILABLE"
