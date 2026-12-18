from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_index_and_health(client):
    assert client.get("/").json() == {"message": "Добро пожаловать в гостевую книгу!"}
    assert client.get("/health").json() == {"status": "ok"}


def test_message_round_trip(client):
    message = {"author": "pytest", "text": str(uuid4())}
    response = client.post("/messages", json=message)
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert client.get("/messages").json()[0] == message


def test_message_requires_text(client):
    assert client.post("/messages", json={"author": "pytest"}).status_code == 422


def test_readiness_and_red_metrics(client):
    assert client.get("/ready").json() == {"status": "ready"}
    assert client.get("/").status_code == 200
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "text/plain" in metrics.headers["content-type"]
    assert 'guestbook_http_requests_total{method="GET",route="/",status="200"}' in metrics.text
    assert 'guestbook_http_request_duration_seconds_bucket{le=' in metrics.text


def test_alert_webhook_requires_token(client):
    payload = {
        "status": "firing",
        "alerts": [{"status": "firing", "labels": {"alertname": "GuestbookHighRequestRate"}}],
    }
    assert client.post("/alerts/webhook", json=payload).status_code == 401
