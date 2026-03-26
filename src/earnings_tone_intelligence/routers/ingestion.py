from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.db import get_session
from earnings_tone_intelligence.models import CompanyProfile, MacroSnapshot
from earnings_tone_intelligence.services.collectors.fed import FedSpeechCollector
from earnings_tone_intelligence.services.collectors.macro import MacroRateCollector
from earnings_tone_intelligence.services.collectors.reddit import RedditCollector
from earnings_tone_intelligence.services.collectors.rss import RSSCollector
from earnings_tone_intelligence.services.collectors.sec import SECCollector
from earnings_tone_intelligence.services.ingestion import IngestionService


router = APIRouter(tags=["ingestion"])


def _company_or_404(session: Session, ticker: str) -> CompanyProfile:
    company = session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
    if not company:
        raise HTTPException(status_code=404, detail="Ticker not found")
    return company


@router.post("/collect/sec/{ticker}")
def collect_sec_filings(ticker: str, session: Session = Depends(get_session)) -> dict[str, object]:
    company = _company_or_404(session, ticker)
    collector = SECCollector()
    documents = collector.fetch_recent_filings(company.ticker)
    ingestion = IngestionService(session)
    stored = ingestion.ingest_documents(documents, company=company)
    session.commit()
    return {"count": len(stored), "ticker": company.ticker}


@router.post("/collect/fed/speeches")
def collect_fed_speeches(session: Session = Depends(get_session)) -> dict[str, object]:
    collector = FedSpeechCollector()
    documents = collector.fetch_recent_speeches()
    ingestion = IngestionService(session)
    stored = ingestion.ingest_documents(documents)
    session.commit()
    return {"count": len(stored)}


@router.post("/collect/rss")
def collect_rss(
    feed_url: str,
    ticker: str | None = None,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    company = _company_or_404(session, ticker) if ticker else None
    collector = RSSCollector()
    documents = collector.fetch_feed(feed_url)
    ingestion = IngestionService(session)
    stored = ingestion.ingest_documents(documents, company=company)
    session.commit()
    return {"count": len(stored), "feed_url": feed_url}


@router.post("/collect/reddit/{ticker}")
def collect_reddit_mentions(ticker: str, session: Session = Depends(get_session)) -> dict[str, object]:
    company = _company_or_404(session, ticker)
    collector = RedditCollector()
    documents = collector.fetch_mentions(company.ticker)
    ingestion = IngestionService(session)
    stored = ingestion.ingest_documents(documents, company=company)
    session.commit()
    return {"count": len(stored), "ticker": company.ticker}


@router.post("/collect/macro/rates")
def collect_macro_rates(session: Session = Depends(get_session)) -> dict[str, object]:
    collector = MacroRateCollector()
    payload = collector.fetch_latest_snapshot()
    snapshot = session.scalar(select(MacroSnapshot).where(MacroSnapshot.as_of == payload["as_of"]))
    if not snapshot:
        snapshot = MacroSnapshot(**payload)
        session.add(snapshot)
    else:
        for key, value in payload.items():
            setattr(snapshot, key, value)
    session.commit()
    return {"status": "ok", "as_of": str(payload["as_of"])}

