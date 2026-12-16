from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from error_handlers import ApiError, register_error_handlers

app = FastAPI()
register_error_handlers(app)


class Body(BaseModel):
    name: str


@app.get("/api-error")
def api_error():
    raise ApiError(400, "SPLIT_SUM_MISMATCH", "The split must add up to ₱10.00")


@app.get("/http-error")
def http_error():
    raise HTTPException(status_code=404, detail="Not here")


@app.post("/validate")
def validate(body: Body):
    return body


@app.get("/boom")
def boom():
    raise RuntimeError("secret internal detail")


client = TestClient(app, raise_server_exceptions=False)


def test_api_error_uses_spec_shape():
    response = client.get("/api-error")

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "SPLIT_SUM_MISMATCH",
            "message": "The split must add up to ₱10.00",
        }
    }


def test_http_exception_maps_status_to_code():
    response = client.get("/http-error")

    assert response.status_code == 404
    assert response.json()["error"] == {"code": "NOT_FOUND", "message": "Not here"}


def test_validation_error_names_the_field():
    response = client.post("/validate", json={})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"].startswith("name:")


def test_unexpected_error_hides_details():
    response = client.get("/boom")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert "secret" not in response.text
    assert error["error_id"]
