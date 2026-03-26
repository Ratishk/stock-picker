from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.db import get_session
from earnings_tone_intelligence.models import CompanyProfile, CorporateCatalyst, MacroEvent, MacroSnapshot, Prediction
from earnings_tone_intelligence.schemas import DashboardOverview
from earnings_tone_intelligence.services.modeling import run_demo_backtest
from earnings_tone_intelligence.time_utils import utcnow_naive


router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/overview", response_model=DashboardOverview)
def overview(session: Session = Depends(get_session)) -> DashboardOverview:
    companies = list(session.scalars(select(CompanyProfile).order_by(CompanyProfile.next_earnings_date)))
    macro_snapshot = session.scalar(select(MacroSnapshot).order_by(desc(MacroSnapshot.as_of)).limit(1))
    catalysts = list(session.scalars(select(CorporateCatalyst).order_by(desc(CorporateCatalyst.published_at)).limit(6)))
    macro_events = list(session.scalars(select(MacroEvent).order_by(desc(MacroEvent.published_at)).limit(6)))

    upcoming = []
    highlighted_evidence = []
    bullish_short = 0
    bullish_long = 0
    for company in companies:
        prediction = session.scalar(
            select(Prediction).where(Prediction.company_id == company.id).order_by(desc(Prediction.as_of)).limit(1)
        )
        if prediction and prediction.short_term_call == "bullish":
            bullish_short += 1
        if prediction and prediction.long_term_call == "bullish":
            bullish_long += 1
        upcoming.append(
            {
                "ticker": company.ticker,
                "name": company.name,
                "sector": company.sector,
                "industry": company.industry,
                "business_model_template": company.business_model_template,
                "next_earnings_date": company.next_earnings_date,
                "short_term_call": prediction.short_term_call if prediction else None,
                "long_term_call": prediction.long_term_call if prediction else None,
                "short_term_confidence": prediction.short_term_confidence if prediction else None,
                "long_term_confidence": prediction.long_term_confidence if prediction else None,
                "bet_type": prediction.bet_type if prediction else None,
            }
        )
        if prediction:
            highlighted_evidence.extend(
                [
                    {
                        "ticker": company.ticker,
                        "driver_type": item["driver_type"],
                        "phrase_or_metric": item["phrase_or_metric"],
                        "impact_score": item["impact_score"],
                    }
                    for item in prediction.evidence_json[:2]
                ]
            )

    return DashboardOverview(
        generated_at=utcnow_naive(),
        summary_cards=[
            {"label": "Covered Tickers", "value": str(len(companies)), "tone": "neutral"},
            {"label": "Bullish Earnings Trades", "value": str(bullish_short), "tone": "positive"},
            {"label": "Bullish 12M Theses", "value": str(bullish_long), "tone": "positive"},
            {
                "label": "Macro Regime",
                "value": macro_snapshot.market_regime_tag if macro_snapshot else "unknown",
                "tone": "neutral",
            },
        ],
        macro_backdrop={
            "effective_fed_funds_rate": getattr(macro_snapshot, "effective_fed_funds_rate", None),
            "two_year_yield": getattr(macro_snapshot, "two_year_yield", None),
            "ten_year_yield": getattr(macro_snapshot, "ten_year_yield", None),
            "curve_slope": getattr(macro_snapshot, "curve_slope", None),
            "market_regime_tag": getattr(macro_snapshot, "market_regime_tag", "unknown"),
        },
        upcoming_earnings=upcoming,
        latest_catalysts=[
            {
                "category": catalyst.category,
                "materiality_score": catalyst.materiality_score,
                "text_evidence": catalyst.text_evidence,
            }
            for catalyst in catalysts
        ],
        latest_macro_events=[
            {
                "title": event.title,
                "event_type": event.event_type,
                "hawkish_dovish_score": event.hawkish_dovish_score,
                "market_regime_tag": event.market_regime_tag,
            }
            for event in macro_events
        ],
        highlighted_evidence=sorted(
            highlighted_evidence,
            key=lambda item: item["impact_score"],
            reverse=True,
        )[:8],
        backtest=run_demo_backtest(),
    )
