from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import main
from service import security

client = TestClient(main.app, raise_server_exceptions=False)
PUBLIC_PATHS = {"/health", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}
METHODS_WITH_BODY = {"POST", "PUT", "PATCH"}
ID = "00000000-0000-0000-0000-000000000001"


def test_every_data_route_rejects_a_missing_token():
    checked = 0
    for route in main.app.routes:
        if not isinstance(route, APIRoute) or route.path in PUBLIC_PATHS:
            continue
        path = route.path.replace("{group_id}", ID).replace("{user_id}", ID)
        for placeholder in ("{expense_id}", "{settlement_id}"):
            path = path.replace(placeholder, ID)
        for method in route.methods - {"HEAD", "OPTIONS"}:
            response = client.request(
                method, path, json={} if method in METHODS_WITH_BODY else None
            )
            assert (
                response.status_code == 401
            ), f"{method} {route.path} answered {response.status_code}"
            checked += 1
    assert checked > 15


def test_responses_carry_security_headers():
    response = client.get("/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_too_many_requests_get_429(monkeypatch):
    security._recent_requests.clear()
    monkeypatch.setattr(security, "RATE_LIMIT_REQUESTS", 3)

    codes = [client.get("/api/v1/me").status_code for _ in range(5)]

    assert codes == [401, 401, 401, 429, 429]
    security._recent_requests.clear()


def test_health_check_is_never_rate_limited(monkeypatch):
    security._recent_requests.clear()
    monkeypatch.setattr(security, "RATE_LIMIT_REQUESTS", 1)

    assert [client.get("/health").status_code for _ in range(3)] == [200, 200, 200]


def test_docs_are_off_in_production(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "https://singil.example.com")
    import importlib

    import config

    importlib.reload(config)
    importlib.reload(main)
    try:
        prod = TestClient(main.app)
        assert prod.get("/docs").status_code == 404
        assert prod.get("/openapi.json").status_code == 404
    finally:
        monkeypatch.undo()
        importlib.reload(config)
        importlib.reload(main)
