from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.db import get_session
from earnings_tone_intelligence.models import CompanyProfile, Prediction
from earnings_tone_intelligence.schemas import PredictionRead
from earnings_tone_intelligence.services.modeling import run_demo_backtest
from earnings_tone_intelligence.services.prediction import PredictionService


router = APIRouter(tags=["predictions"])


def _serialize(payload: dict[str, object]) -> PredictionRead:
    return PredictionRead(
        id=int(payload.get("id", 0)),
        ticker=str(payload["ticker"]),
        as_of=payload["as_of"],
        earnings_date=payload["earnings_date"],
        short_term_call=str(payload["short_term_call"]),
        short_term_confidence=float(payload["short_term_confidence"]),
        short_term_expected_move=float(payload["short_term_expected_move"]),
        long_term_call=str(payload["long_term_call"]),
        long_term_confidence=float(payload["long_term_confidence"]),
        twelve_month_expected_alpha=float(payload["twelve_month_expected_alpha"]),
        bet_type=str(payload["bet_type"]),
        evidence=payload["evidence"],
    )


@router.post("/predictions/{ticker}/refresh", response_model=PredictionRead)
def refresh_prediction(ticker: str, session: Session = Depends(get_session)) -> PredictionRead:
    service = PredictionService(session)
    payload = service.refresh_prediction(ticker)
    company = session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
    prediction = Prediction(
        company_id=company.id,
        as_of=payload["as_of"],
        earnings_date=payload["earnings_date"],
        short_term_call=payload["short_term_call"],
        short_term_confidence=payload["short_term_confidence"],
        short_term_expected_move=payload["short_term_expected_move"],
        long_term_call=payload["long_term_call"],
        long_term_confidence=payload["long_term_confidence"],
        twelve_month_expected_alpha=payload["twelve_month_expected_alpha"],
        bet_type=payload["bet_type"],
        evidence_json=payload["evidence"],
    )
    session.add(prediction)
    session.commit()
    session.refresh(prediction)
    payload["id"] = prediction.id
    return _serialize(payload)


@router.get("/predictions/{ticker}", response_model=PredictionRead)
def latest_prediction(ticker: str, session: Session = Depends(get_session)) -> PredictionRead:
    service = PredictionService(session)
    payload = service.latest_prediction_payload(ticker)
    if not payload:
        payload = service.refresh_prediction(ticker)
        company = session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
        prediction = Prediction(
            company_id=company.id,
            as_of=payload["as_of"],
            earnings_date=payload["earnings_date"],
            short_term_call=payload["short_term_call"],
            short_term_confidence=payload["short_term_confidence"],
            short_term_expected_move=payload["short_term_expected_move"],
            long_term_call=payload["long_term_call"],
            long_term_confidence=payload["long_term_confidence"],
            twelve_month_expected_alpha=payload["twelve_month_expected_alpha"],
            bet_type=payload["bet_type"],
            evidence_json=payload["evidence"],
        )
        session.add(prediction)
        session.commit()
        session.refresh(prediction)
        payload["id"] = prediction.id
    return _serialize(payload)


@router.get("/backtests/demo")
def demo_backtest() -> dict[str, object]:
    return run_demo_backtest()

