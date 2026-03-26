from __future__ import annotations

from datetime import timedelta
from statistics import mean

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.models import (
    CompanyProfile,
    CorporateCatalyst,
    DocumentSegment,
    FinancialSnapshot,
    MacroEvent,
    MacroSnapshot,
    SourceDocument,
)
from earnings_tone_intelligence.services.industry_metrics import template_specific_score
from earnings_tone_intelligence.services.valuation import valuation_gap_score
from earnings_tone_intelligence.time_utils import utcnow_naive


def _avg(values: list[float]) -> float:
    return mean(values) if values else 0.0


class FeatureAssembler:
    def __init__(self, session: Session):
        self.session = session

    def _latest_financial(self, company_id: int) -> FinancialSnapshot | None:
        return self.session.scalar(
            select(FinancialSnapshot)
            .where(FinancialSnapshot.company_id == company_id)
            .order_by(desc(FinancialSnapshot.as_of))
            .limit(1)
        )

    def _latest_macro_snapshot(self) -> MacroSnapshot | None:
        return self.session.scalar(select(MacroSnapshot).order_by(desc(MacroSnapshot.as_of)).limit(1))

    def _recent_segments(self, company_id: int, lookback_days: int = 120) -> list[DocumentSegment]:
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        statement = (
            select(DocumentSegment)
            .join(SourceDocument, DocumentSegment.document_id == SourceDocument.id)
            .where(SourceDocument.company_id == company_id)
            .where(SourceDocument.published_at.is_(None) | (SourceDocument.published_at >= cutoff))
            .order_by(desc(SourceDocument.published_at), DocumentSegment.ordinal)
            .limit(80)
        )
        return list(self.session.scalars(statement))

    def _recent_catalysts(self, company_id: int, lookback_days: int = 180) -> list[CorporateCatalyst]:
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        statement = (
            select(CorporateCatalyst)
            .where(CorporateCatalyst.company_id == company_id)
            .where(CorporateCatalyst.published_at.is_(None) | (CorporateCatalyst.published_at >= cutoff))
            .order_by(desc(CorporateCatalyst.published_at))
            .limit(20)
        )
        return list(self.session.scalars(statement))

    def _recent_macro_events(self, lookback_days: int = 30) -> list[MacroEvent]:
        cutoff = utcnow_naive() - timedelta(days=lookback_days)
        return list(
            self.session.scalars(
                select(MacroEvent)
                .where(MacroEvent.published_at.is_(None) | (MacroEvent.published_at >= cutoff))
                .order_by(desc(MacroEvent.published_at))
                .limit(20)
            )
        )

    def _macro_alignment(self, company: CompanyProfile, hawkish_score: float, curve_slope: float) -> float:
        if company.business_model_template == "banks":
            return max(-1.0, min(1.0, 0.35 * hawkish_score - 0.2 * curve_slope))
        if company.business_model_template in {"reits", "software_saas", "semiconductors_hardware"}:
            return max(-1.0, min(1.0, -0.5 * hawkish_score + 0.15 * curve_slope))
        return max(-1.0, min(1.0, -0.25 * hawkish_score))

    def build(self, company: CompanyProfile) -> dict[str, object]:
        financial = self._latest_financial(company.id)
        segments = self._recent_segments(company.id)
        catalysts = self._recent_catalysts(company.id)
        macro_snapshot = self._latest_macro_snapshot()
        macro_events = self._recent_macro_events()

        sentiment = _avg([segment.sentiment_score for segment in segments])
        uncertainty = _avg([segment.uncertainty_score for segment in segments])
        forward_score = _avg([segment.forward_looking_score for segment in segments])
        company_hawkish = _avg([segment.hawkish_dovish_score for segment in segments])
        macro_hawkish = _avg([event.hawkish_dovish_score for event in macro_events])
        catalyst_intensity = sum(c.materiality_score for c in catalysts[:5]) / max(len(catalysts[:5]), 1)
        guidance_signal = _avg(
            [
                segment.sentiment_score + segment.forward_looking_score - segment.uncertainty_score
                for segment in segments
            ]
        )

        financial_quality = 0.0
        valuation_score = 0.0
        industry_score = 0.0
        industry_evidence: list[str] = []
        if financial:
            financial_quality = max(
                -1.0,
                min(
                    1.0,
                    0.25 * (financial.revenue_growth or 0.0)
                    + 0.20 * (financial.eps_growth or 0.0)
                    + 0.18 * (financial.free_cash_flow_margin or 0.0)
                    + 0.12 * (financial.estimate_revision_score or 0.0)
                    + 0.12 * (financial.prior_surprise_score or 0.0)
                    + 0.08 * (financial.liquidity_ratio or 0.0)
                    - 0.12 * (financial.leverage_ratio or 0.0),
                ),
            )
            valuation_score = valuation_gap_score(financial.valuation_multiple, financial.peer_median_multiple)
            industry_score, industry_evidence = template_specific_score(
                company.business_model_template,
                financial.kpi_blob,
            )

        curve_slope = macro_snapshot.curve_slope if macro_snapshot and macro_snapshot.curve_slope is not None else 0.0
        macro_alignment = self._macro_alignment(company, macro_hawkish, curve_slope)

        return {
            "company": company,
            "financial": financial,
            "segments": segments,
            "catalysts": catalysts,
            "macro_events": macro_events,
            "macro_snapshot": macro_snapshot,
            "text_sentiment": sentiment,
            "text_uncertainty": uncertainty,
            "text_forward": forward_score,
            "company_hawkish": company_hawkish,
            "macro_hawkish": macro_hawkish,
            "guidance_signal": guidance_signal,
            "financial_quality": financial_quality,
            "valuation_score": valuation_score,
            "industry_score": industry_score,
            "macro_alignment": macro_alignment,
            "catalyst_intensity": max(-1.0, min(1.0, catalyst_intensity)),
            "industry_evidence": industry_evidence,
        }
