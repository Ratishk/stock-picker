from __future__ import annotations

from math import exp

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.models import CompanyProfile, Prediction
from earnings_tone_intelligence.services.features import FeatureAssembler
from earnings_tone_intelligence.time_utils import utcnow_naive


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + exp(-value))


def _bounded(value: float) -> float:
    return max(-1.0, min(1.0, value))


def _classify(score: float) -> str:
    if score > 0.12:
        return "bullish"
    if score < -0.12:
        return "bearish"
    return "neutral"


def _bet_type(short_call: str, long_call: str) -> str:
    if short_call == "bullish" and long_call == "bullish":
        return "both"
    if short_call == "bullish" and long_call != "bullish":
        return "short-term only"
    if long_call == "bullish" and short_call != "bullish":
        return "long-term only"
    if short_call == "bearish" and long_call == "bearish":
        return "neither"
    return "conflicted"


class PredictionService:
    def __init__(self, session: Session):
        self.session = session
        self.features = FeatureAssembler(session)

    def _company(self, ticker: str) -> CompanyProfile:
        company = self.session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
        if not company:
            raise ValueError(f"Ticker {ticker} not found")
        return company

    def _latest_prediction(self, company_id: int) -> Prediction | None:
        return self.session.scalar(
            select(Prediction).where(Prediction.company_id == company_id).order_by(desc(Prediction.as_of)).limit(1)
        )

    def refresh_prediction(self, ticker: str) -> dict[str, object]:
        company = self._company(ticker)
        feature_payload = self.features.build(company)

        short_score = _bounded(
            0.22 * feature_payload["text_sentiment"]
            - 0.16 * feature_payload["text_uncertainty"]
            + 0.18 * feature_payload["guidance_signal"]
            + 0.10 * feature_payload["catalyst_intensity"]
            + 0.14 * feature_payload["financial_quality"]
            + 0.12 * feature_payload["macro_alignment"]
            + 0.08 * feature_payload["industry_score"]
        )
        long_score = _bounded(
            0.26 * feature_payload["financial_quality"]
            + 0.18 * feature_payload["valuation_score"]
            + 0.16 * feature_payload["industry_score"]
            + 0.14 * feature_payload["macro_alignment"]
            + 0.12 * feature_payload["text_forward"]
            - 0.10 * feature_payload["text_uncertainty"]
            + 0.08 * feature_payload["catalyst_intensity"]
        )

        short_call = _classify(short_score)
        long_call = _classify(long_score)

        evidence = [
            {
                "driver_type": "text",
                "source_ref": company.ticker,
                "phrase_or_metric": "executive sentiment",
                "direction": "positive" if feature_payload["text_sentiment"] >= 0 else "negative",
                "impact_score": round(abs(float(feature_payload["text_sentiment"])), 4),
            },
            {
                "driver_type": "financial",
                "source_ref": company.ticker,
                "phrase_or_metric": "financial quality",
                "direction": "positive" if feature_payload["financial_quality"] >= 0 else "negative",
                "impact_score": round(abs(float(feature_payload["financial_quality"])), 4),
            },
            {
                "driver_type": "valuation",
                "source_ref": company.ticker,
                "phrase_or_metric": "peer-relative multiple gap",
                "direction": "positive" if feature_payload["valuation_score"] >= 0 else "negative",
                "impact_score": round(abs(float(feature_payload["valuation_score"])), 4),
            },
            {
                "driver_type": "macro",
                "source_ref": "FED",
                "phrase_or_metric": "macro alignment",
                "direction": "positive" if feature_payload["macro_alignment"] >= 0 else "negative",
                "impact_score": round(abs(float(feature_payload["macro_alignment"])), 4),
            },
        ]
        evidence.extend(
            {
                "driver_type": "industry",
                "source_ref": company.business_model_template,
                "phrase_or_metric": phrase,
                "direction": "positive",
                "impact_score": 0.1,
            }
            for phrase in feature_payload["industry_evidence"][:2]
        )

        return {
            "ticker": company.ticker,
            "as_of": utcnow_naive(),
            "earnings_date": company.next_earnings_date,
            "short_term_call": short_call,
            "short_term_confidence": round(_sigmoid(abs(short_score) * 4), 4),
            "short_term_expected_move": round(short_score * 8, 4),
            "long_term_call": long_call,
            "long_term_confidence": round(_sigmoid(abs(long_score) * 4), 4),
            "twelve_month_expected_alpha": round(long_score * 18, 4),
            "bet_type": _bet_type(short_call, long_call),
            "evidence": sorted(evidence, key=lambda item: item["impact_score"], reverse=True),
        }

    def latest_prediction_payload(self, ticker: str) -> dict[str, object] | None:
        company = self._company(ticker)
        prediction = self._latest_prediction(company.id)
        if not prediction:
            return None
        return {
            "id": prediction.id,
            "ticker": company.ticker,
            "as_of": prediction.as_of,
            "earnings_date": prediction.earnings_date,
            "short_term_call": prediction.short_term_call,
            "short_term_confidence": prediction.short_term_confidence,
            "short_term_expected_move": prediction.short_term_expected_move,
            "long_term_call": prediction.long_term_call,
            "long_term_confidence": prediction.long_term_confidence,
            "twelve_month_expected_alpha": prediction.twelve_month_expected_alpha,
            "bet_type": prediction.bet_type,
            "evidence": prediction.evidence_json,
        }
