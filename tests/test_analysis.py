from fastapi.testclient import TestClient

from earnings_tone_intelligence.main import app


def test_analysis_endpoint_returns_ticker_payload():
    with TestClient(app) as client:
        response = client.post("/api/v1/analysis/NVDA?refresh_live=false")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ticker"] == "NVDA"
    assert payload["short_term_call"] in {"bullish", "neutral", "bearish"}
    assert payload["long_term_call"] in {"bullish", "neutral", "bearish"}
    assert "graphs" in payload
    assert "ml_validation" in payload
