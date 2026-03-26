from fastapi.testclient import TestClient

from earnings_tone_intelligence.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_overview_contains_cards():
    with TestClient(app) as client:
        response = client.get("/api/v1/dashboard/overview")

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary_cards"]
    assert "macro_backdrop" in payload
