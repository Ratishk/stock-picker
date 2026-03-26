from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.db import get_session
from earnings_tone_intelligence.models import CompanyProfile
from earnings_tone_intelligence.schemas import CompanyProfileCreate, CompanyProfileRead
from earnings_tone_intelligence.seed import seed_demo_data


router = APIRouter(tags=["companies"])


@router.get("/companies", response_model=list[CompanyProfileRead])
def list_companies(session: Session = Depends(get_session)) -> list[CompanyProfile]:
    return list(session.scalars(select(CompanyProfile).order_by(CompanyProfile.ticker)))


@router.get("/companies/{ticker}", response_model=CompanyProfileRead)
def get_company(ticker: str, session: Session = Depends(get_session)) -> CompanyProfile:
    company = session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
    if not company:
        raise HTTPException(status_code=404, detail="Ticker not found")
    return company


@router.post("/companies", response_model=CompanyProfileRead)
def create_company(
    payload: CompanyProfileCreate,
    session: Session = Depends(get_session),
) -> CompanyProfile:
    existing = session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == payload.ticker.upper()))
    if existing:
        raise HTTPException(status_code=409, detail="Ticker already exists")
    company = CompanyProfile(**payload.model_dump(), ticker=payload.ticker.upper())
    session.add(company)
    session.commit()
    session.refresh(company)
    return company


@router.post("/companies/demo-seed")
def reseed_demo(session: Session = Depends(get_session)) -> dict[str, object]:
    seed_demo_data(session)
    session.commit()
    return {"status": "ok"}

