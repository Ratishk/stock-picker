from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from earnings_tone_intelligence.db import get_session
from earnings_tone_intelligence.schemas import TickerAnalysisRead
from earnings_tone_intelligence.services.analysis import TickerAnalysisService


router = APIRouter(tags=["analysis"])


@router.post("/analysis/{ticker}", response_model=TickerAnalysisRead)
def analyze_ticker(
    ticker: str,
    refresh_live: bool = Query(default=True),
    session: Session = Depends(get_session),
) -> TickerAnalysisRead:
    try:
        payload = TickerAnalysisService(session).run(ticker, refresh_live=refresh_live)
        session.commit()
        return TickerAnalysisRead(**payload)
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(exc)) from exc
