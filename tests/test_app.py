import pytest

from app.main import create_app


@pytest.fixture()
def client():
    return create_app({"TESTING": True, "MAX_ITEMS": 2}).test_client()


def test_health_and_ready(client):
    assert client.get("/healthz").get_json()["status"] == "ok"
    assert client.get("/readyz").get_json()["status"] == "ready"


def test_create_and_read_item(client):
    created = client.post("/api/items", json={"name": "  disk  "})
    assert created.status_code == 201
    item = created.get_json()
    assert item["name"] == "disk"
    assert client.get(f"/api/items/{item['id']}").get_json() == item
    assert client.get("/api/items").get_json() == [item]


@pytest.mark.parametrize("body", [None, {}, {"name": ""}, {"name": "   "}, {"name": 5}, {"name": "x" * 101}])
def test_rejects_invalid_names(client, body):
    response = client.post("/api/items", json=body)
    assert response.status_code == 400


def test_unknown_item_is_404(client):
    assert client.get("/api/items/does-not-exist").status_code == 404


def test_item_limit(client):
    assert client.post("/api/items", json={"name": "a"}).status_code == 201
    assert client.post("/api/items", json={"name": "b"}).status_code == 201
    assert client.post("/api/items", json={"name": "c"}).status_code == 429


def test_metrics_count_requests_by_route(client):
    client.get("/healthz")
    client.get("/healthz")
    body = client.get("/metrics").get_data(as_text=True)
    assert 'http_requests_total{method="GET",route="/healthz",status="200"} 2.0' in body
    assert "http_request_duration_seconds_bucket" in body


def test_security_and_trace_headers(client):
    response = client.get("/healthz", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
