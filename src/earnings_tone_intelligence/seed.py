from __future__ import annotations

import hashlib
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.models import (
    CompanyProfile,
    CorporateCatalyst,
    DocumentSegment,
    FinancialSnapshot,
    MacroEvent,
    MacroSnapshot,
    Prediction,
    SourceDocument,
)
from earnings_tone_intelligence.services.prediction import PredictionService
from earnings_tone_intelligence.services.text_features import TextFeatureExtractor
from earnings_tone_intelligence.time_utils import utcnow_naive


def _doc_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def seed_demo_data(session: Session) -> None:
    existing = session.scalar(select(CompanyProfile.id).limit(1))
    if existing:
        return

    companies = [
        CompanyProfile(
            ticker="NVDA",
            name="NVIDIA Corporation",
            cik="1045810",
            sector="Technology",
            industry="Semiconductors",
            business_model_template="semiconductors_hardware",
            peer_group_id="semis",
            macro_sensitivity_tags=["ai", "capex", "rates"],
            valuation_framework=["ev_revenue", "ev_ebitda"],
            ir_homepage="https://investor.nvidia.com",
            news_url="https://nvidianews.nvidia.com/news",
            events_url="https://investor.nvidia.com/events-and-presentations/default.aspx",
            transcript_provider="alpha_vantage",
            next_earnings_date=date.today() + timedelta(days=22),
        ),
        CompanyProfile(
            ticker="JPM",
            name="JPMorgan Chase & Co.",
            cik="19617",
            sector="Financials",
            industry="Banks",
            business_model_template="banks",
            peer_group_id="money_center_banks",
            macro_sensitivity_tags=["rates", "credit", "yield_curve"],
            valuation_framework=["p_tbv", "p_e"],
            ir_homepage="https://www.jpmorganchase.com/ir",
            news_url="https://www.jpmorganchase.com/news-stories",
            events_url="https://www.jpmorganchase.com/ir/events-and-presentations",
            transcript_provider="fmp",
            next_earnings_date=date.today() + timedelta(days=28),
        ),
        CompanyProfile(
            ticker="PLD",
            name="Prologis, Inc.",
            cik="1045609",
            sector="Real Estate",
            industry="Industrial REITs",
            business_model_template="reits",
            peer_group_id="industrial_reits",
            macro_sensitivity_tags=["rates", "logistics", "occupancy"],
            valuation_framework=["p_ffo", "ev_ebitda"],
            ir_homepage="https://ir.prologis.com",
            news_url="https://ir.prologis.com/news-and-events",
            events_url="https://ir.prologis.com/news-and-events/events-and-presentations",
            transcript_provider="alpha_vantage",
            next_earnings_date=date.today() + timedelta(days=35),
        ),
    ]
    session.add_all(companies)
    session.flush()

    financials = [
        FinancialSnapshot(
            company_id=companies[0].id,
            as_of=date.today() - timedelta(days=18),
            fiscal_quarter="FY2026-Q4",
            revenue_growth=0.78,
            eps_growth=0.95,
            gross_margin=0.76,
            free_cash_flow_margin=0.48,
            leverage_ratio=0.26,
            liquidity_ratio=4.9,
            estimate_revision_score=0.82,
            prior_surprise_score=0.71,
            valuation_multiple=22.5,
            peer_median_multiple=18.7,
            kpi_blob={"inventory_days": 83, "capex_intensity": 0.11, "ai_mix": 0.59},
        ),
        FinancialSnapshot(
            company_id=companies[1].id,
            as_of=date.today() - timedelta(days=25),
            fiscal_quarter="FY2026-Q1",
            revenue_growth=0.12,
            eps_growth=0.17,
            gross_margin=0.0,
            free_cash_flow_margin=0.0,
            leverage_ratio=10.1,
            liquidity_ratio=1.08,
            estimate_revision_score=0.41,
            prior_surprise_score=0.36,
            valuation_multiple=2.1,
            peer_median_multiple=2.4,
            kpi_blob={"nim": 0.032, "cet1": 0.151, "rotce": 0.22, "charge_offs": 0.005},
        ),
        FinancialSnapshot(
            company_id=companies[2].id,
            as_of=date.today() - timedelta(days=29),
            fiscal_quarter="FY2025-Q4",
            revenue_growth=0.09,
            eps_growth=0.06,
            gross_margin=0.72,
            free_cash_flow_margin=0.29,
            leverage_ratio=5.1,
            liquidity_ratio=1.45,
            estimate_revision_score=0.22,
            prior_surprise_score=0.18,
            valuation_multiple=20.4,
            peer_median_multiple=18.2,
            kpi_blob={"ffo_growth": 0.08, "occupancy": 0.972, "lease_spreads": 0.37},
        ),
    ]
    session.add_all(financials)

    documents = [
        SourceDocument(
            company_id=companies[0].id,
            source_type="press_release",
            event_type="earnings_release",
            title="NVIDIA reports record data center demand",
            canonical_url="https://example.com/nvda-q4-release",
            source_priority=10,
            published_at=utcnow_naive() - timedelta(days=18),
            fiscal_quarter="FY2026-Q4",
            raw_text=(
                "We delivered record revenue, raised our capacity outlook, and see durable demand "
                "across hyperscale and enterprise AI workloads. We remain confident in supply execution."
            ),
            metadata_json={"origin": "demo"},
            url_hash=_doc_hash("https://example.com/nvda-q4-release"),
        ),
        SourceDocument(
            company_id=companies[1].id,
            source_type="transcript",
            event_type="earnings_call",
            title="JPMorgan earnings call transcript excerpt",
            canonical_url="https://example.com/jpm-call",
            source_priority=15,
            published_at=utcnow_naive() - timedelta(days=24),
            fiscal_quarter="FY2026-Q1",
            speaker_map={"Jamie Dimon": "CEO", "Jeremy Barnum": "CFO"},
            raw_text=(
                "Jamie Dimon: Consumer remains resilient, but we are watching delinquencies closely. "
                "Jeremy Barnum: Net interest income should stabilize, though we remain prudent on credit reserves."
            ),
            metadata_json={"origin": "demo"},
            url_hash=_doc_hash("https://example.com/jpm-call"),
        ),
        SourceDocument(
            company_id=companies[2].id,
            source_type="press_release",
            event_type="material_agreement",
            title="Prologis announces major logistics partnership",
            canonical_url="https://example.com/pld-deal",
            source_priority=20,
            published_at=utcnow_naive() - timedelta(days=7),
            fiscal_quarter="FY2025-Q4",
            raw_text=(
                "Prologis entered a strategic partnership to expand cold chain capacity near major coastal hubs. "
                "Management expects the agreement to support occupancy and rent spreads through next year."
            ),
            metadata_json={"origin": "demo"},
            url_hash=_doc_hash("https://example.com/pld-deal"),
        ),
        SourceDocument(
            source_type="fed_speech",
            event_type="macro_speech",
            title="Chair Powell remarks on inflation progress",
            canonical_url="https://example.com/powell-remarks",
            source_priority=5,
            published_at=utcnow_naive() - timedelta(days=4),
            raw_text=(
                "Inflation has moderated but remains above target. We can be patient as we assess incoming data, "
                "and policy remains well positioned to respond if progress stalls."
            ),
            metadata_json={"origin": "demo"},
            url_hash=_doc_hash("https://example.com/powell-remarks"),
        ),
    ]
    session.add_all(documents)
    session.flush()

    extractor = TextFeatureExtractor()
    for document in documents:
        for ordinal, segment in enumerate(extractor.segment_document(document.raw_text), start=1):
            document_segment = DocumentSegment(
                document_id=document.id,
                ordinal=ordinal,
                segment_type=segment["segment_type"],
                section_label=segment.get("section_label"),
                speaker=segment.get("speaker"),
                text=segment["text"],
                token_count=segment["token_count"],
                sentiment_score=segment["sentiment_score"],
                uncertainty_score=segment["uncertainty_score"],
                forward_looking_score=segment["forward_looking_score"],
                hawkish_dovish_score=segment["hawkish_dovish_score"],
            )
            session.add(document_segment)

    session.add(
        MacroSnapshot(
            as_of=date.today() - timedelta(days=1),
            effective_fed_funds_rate=5.33,
            two_year_yield=4.61,
            ten_year_yield=4.23,
            curve_slope=-0.38,
            rate_volatility=0.21,
            market_regime_tag="restrictive",
            notes={"inflation_trend": "moderating", "jobs": "resilient"},
        )
    )
    session.add(
        MacroEvent(
            document_id=documents[-1].id,
            event_type="fed_speech",
            speaker="Jerome Powell",
            title=documents[-1].title,
            published_at=documents[-1].published_at,
            hawkish_dovish_score=extractor.score_hawkish_dovish(documents[-1].raw_text),
            rate_context={"curve_slope": -0.38, "dff": 5.33},
            market_regime_tag="restrictive",
        )
    )

    session.add_all(
        [
            CorporateCatalyst(
                company_id=companies[0].id,
                document_id=documents[0].id,
                category="capacity_expansion",
                published_at=documents[0].published_at,
                materiality_score=0.76,
                related_filing="8-K",
                text_evidence="raised our capacity outlook",
            ),
            CorporateCatalyst(
                company_id=companies[1].id,
                document_id=documents[1].id,
                category="reserve_caution",
                published_at=documents[1].published_at,
                materiality_score=0.49,
                related_filing="earnings_call",
                text_evidence="remain prudent on credit reserves",
            ),
            CorporateCatalyst(
                company_id=companies[2].id,
                document_id=documents[2].id,
                category="strategic_partnership",
                published_at=documents[2].published_at,
                materiality_score=0.63,
                related_filing="8-K",
                text_evidence="strategic partnership to expand cold chain capacity",
            ),
        ]
    )
    session.flush()

    prediction_service = PredictionService(session)
    for company in companies:
        prediction = prediction_service.refresh_prediction(company.ticker)
        session.add(
            Prediction(
                company_id=company.id,
                as_of=prediction["as_of"],
                earnings_date=prediction["earnings_date"],
                short_term_call=prediction["short_term_call"],
                short_term_confidence=prediction["short_term_confidence"],
                short_term_expected_move=prediction["short_term_expected_move"],
                long_term_call=prediction["long_term_call"],
                long_term_confidence=prediction["long_term_confidence"],
                twelve_month_expected_alpha=prediction["twelve_month_expected_alpha"],
                bet_type=prediction["bet_type"],
                evidence_json=prediction["evidence"],
            )
        )
