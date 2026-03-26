from earnings_tone_intelligence.db import init_db, session_scope
from earnings_tone_intelligence.seed import seed_demo_data
from earnings_tone_intelligence.services.prediction import PredictionService


def test_prediction_refresh_returns_expected_shape():
    init_db()
    with session_scope() as session:
        seed_demo_data(session)
        payload = PredictionService(session).refresh_prediction("NVDA")

    assert payload["ticker"] == "NVDA"
    assert payload["short_term_call"] in {"bullish", "neutral", "bearish"}
    assert payload["long_term_call"] in {"bullish", "neutral", "bearish"}
    assert payload["bet_type"] in {"both", "short-term only", "long-term only", "neither", "conflicted"}
    assert payload["evidence"]

