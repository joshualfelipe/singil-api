import time
from uuid import uuid4

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from config import settings
from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from error_handlers import register_error_handlers

SECRET = "test-secret-with-at-least-32-characters!"
USER_ID = str(uuid4())

app = FastAPI()
register_error_handlers(app)


@app.get("/protected")
def protected(user: CurrentUser = Depends(get_current_user)):
    return {"user_id": str(user.user_id), "name": user.name}


client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", SECRET)


def make_token(secret=SECRET, **overrides) -> str:
    claims = {
        "sub": USER_ID,
        "email": "ana@example.com",
        "aud": "authenticated",
        "exp": int(time.time()) + 3600,
        "user_metadata": {"full_name": "Ana Cruz"},
    }
    claims.update(overrides)
    return jwt.encode(claims, secret, algorithm="HS256")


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


def test_token_signed_with_another_secret_is_401():
    assert get_protected(make_token(secret="x" * 40)).status_code == 401


def test_wrong_audience_is_401():
    assert get_protected(make_token(aud="anon")).status_code == 401


def test_token_without_email_is_401():
    assert get_protected(make_token(email=None)).status_code == 401


def test_empty_secret_is_500_not_accepted(monkeypatch):
    token = make_token()
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", "")

    response = get_protected(token)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "AUTH_NOT_CONFIGURED"
