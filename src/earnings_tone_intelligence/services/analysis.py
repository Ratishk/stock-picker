from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from statistics import mean
from typing import Any

from sqlalchemy import desc, select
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
from earnings_tone_intelligence.services.collectors.fed import FedSpeechCollector
from earnings_tone_intelligence.services.collectors.macro import MacroRateCollector
from earnings_tone_intelligence.services.collectors.prices import PriceCollector
from earnings_tone_intelligence.services.collectors.reddit import RedditCollector
from earnings_tone_intelligence.services.collectors.rss import RSSCollector
from earnings_tone_intelligence.services.collectors.sec import SECCollector
from earnings_tone_intelligence.services.company_discovery import CompanyDiscoveryService
from earnings_tone_intelligence.services.features import FeatureAssembler
from earnings_tone_intelligence.services.ingestion import IngestionService
from earnings_tone_intelligence.services.modeling import HistoricalModelRecord, train_company_horizon
from earnings_tone_intelligence.services.industry_metrics import template_specific_score
from earnings_tone_intelligence.services.valuation import valuation_gap_score
from earnings_tone_intelligence.services.prediction import PredictionService
from earnings_tone_intelligence.time_utils import utcnow_naive


def _avg(values: list[float]) -> float:
    return mean(values) if values else 0.0


def _probability_from_call(call: str, confidence: float) -> float:
    if call == "bullish":
        return min(0.95, 0.5 + confidence * 0.45)
    if call == "bearish":
        return max(0.05, 0.5 - confidence * 0.45)
    return 0.5


def _call_from_probability(probability: float) -> str:
    if probability >= 0.56:
        return "bullish"
    if probability <= 0.44:
        return "bearish"
    return "neutral"


def _display_accuracy(metric: float | None) -> str:
    return "n/a" if metric is None else f"{round(metric * 100)}%"


class TickerAnalysisService:
    def __init__(self, session: Session):
        self.session = session
        self.discovery = CompanyDiscoveryService(session)
        self.ingestion = IngestionService(session)
        self.sec = SECCollector()
        self.reddit = RedditCollector()
        self.rss = RSSCollector()
        self.fed = FedSpeechCollector()
        self.macro = MacroRateCollector()
        self.prices = PriceCollector()

    def _company(self, ticker: str) -> CompanyProfile:
        company = self.session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == ticker.upper()))
        if not company:
            raise ValueError(f"Ticker {ticker.upper()} not found")
        return company

    def _collect_live_sources(self, company: CompanyProfile) -> list[dict[str, Any]]:
        collection_log: list[dict[str, Any]] = []

        try:
            payload = self.macro.fetch_latest_snapshot()
            snapshot = self.session.scalar(select(MacroSnapshot).where(MacroSnapshot.as_of == payload["as_of"]))
            if not snapshot:
                self.session.add(MacroSnapshot(**payload))
            else:
                for key, value in payload.items():
                    setattr(snapshot, key, value)
            collection_log.append({"source": "macro_rates", "count": 1})
        except Exception as exc:
            collection_log.append({"source": "macro_rates", "count": 0, "error": str(exc)})

        try:
            fed_docs = self.fed.fetch_recent_speeches(limit=3)
            stored = self.ingestion.ingest_documents(fed_docs)
            collection_log.append({"source": "fed_speeches", "count": len(stored)})
        except Exception as exc:
            collection_log.append({"source": "fed_speeches", "count": 0, "error": str(exc)})

        try:
            sec_docs = self.sec.fetch_recent_filings(company.ticker, limit=12)
            stored = self.ingestion.ingest_documents(sec_docs, company=company)
            collection_log.append({"source": "sec_filings", "count": len(stored)})
        except Exception as exc:
            collection_log.append({"source": "sec_filings", "count": 0, "error": str(exc)})

        try:
            reddit_docs = self.reddit.fetch_mentions(company.ticker, limit=12)
            stored = self.ingestion.ingest_documents(reddit_docs, company=company)
            collection_log.append({"source": "reddit", "count": len(stored)})
        except Exception as exc:
            collection_log.append({"source": "reddit", "count": 0, "error": str(exc)})

        try:
            query = f"{company.ticker} {company.name} earnings"
            news_docs = self.rss.search_google_news(query, limit=8)
            stored = self.ingestion.ingest_documents(news_docs, company=company)
            collection_log.append({"source": "market_news", "count": len(stored)})
        except Exception as exc:
            collection_log.append({"source": "market_news", "count": 0, "error": str(exc)})

        return collection_log

    def _nearest_base_index(self, history: list[dict[str, Any]], published_date: date) -> int | None:
        for index, row in enumerate(history):
            # Use the next trading day to reduce same-day timing ambiguity
            # (e.g., after-hours filings or intraday publications).
            if row["date"] > published_date:
                return index
        return None

    def _future_return(self, history: list[dict[str, Any]], base_index: int | None, periods: int) -> float | None:
        if base_index is None:
            return None
        future_index = base_index + periods
        if future_index >= len(history):
            return None
        base_close = history[base_index]["close"]
        future_close = history[future_index]["close"]
        if not base_close:
            return None
        return float((future_close - base_close) / base_close)

    def _macro_before(self, published_at: datetime | None) -> float:
        if not published_at:
            return 0.0
        cutoff = published_at - timedelta(days=14)
        scores = list(
            self.session.scalars(
                select(MacroEvent.hawkish_dovish_score)
                .where(MacroEvent.published_at.is_not(None))
                .where(MacroEvent.published_at >= cutoff)
                .where(MacroEvent.published_at <= published_at)
            )
        )
        return _avg(scores)

    def _build_history(self, company: CompanyProfile, include_market_data: bool) -> tuple[list[HistoricalModelRecord], list[dict[str, Any]]]:
        documents = list(
            self.session.scalars(
                select(SourceDocument)
                .where(SourceDocument.company_id == company.id)
                .where(SourceDocument.published_at.is_not(None))
                .order_by(SourceDocument.published_at)
            )
        )
        history = self.prices.fetch_history(company.ticker) if include_market_data else []
        financials = list(
            self.session.scalars(
                select(FinancialSnapshot)
                .where(FinancialSnapshot.company_id == company.id)
                .order_by(FinancialSnapshot.as_of)
            )
        )
        records: list[HistoricalModelRecord] = []
        events: list[dict[str, Any]] = []
        fin_ptr = 0
        current_fin: FinancialSnapshot | None = None

        for document in documents:
            segments = document.segments
            if not segments:
                continue
            published_date = document.published_at.date()
            while fin_ptr < len(financials) and financials[fin_ptr].as_of <= published_date:
                current_fin = financials[fin_ptr]
                fin_ptr += 1
            base_index = self._nearest_base_index(history, published_date) if history else None
            short_return = self._future_return(history, base_index, 5) if history else None
            long_return = self._future_return(history, base_index, 63) if history else None
            catalyst_scores = [c.materiality_score for c in document.catalysts]
            q_and_a_ratio = (
                sum(1 for segment in segments if segment.section_label == "q_and_a") / len(segments)
                if segments
                else 0.0
            )
            financial_quality = 0.0
            valuation_score = 0.0
            industry_score = 0.0
            if current_fin is not None:
                financial_quality = max(
                    -1.0,
                    min(
                        1.0,
                        0.25 * (current_fin.revenue_growth or 0.0)
                        + 0.20 * (current_fin.eps_growth or 0.0)
                        + 0.18 * (current_fin.free_cash_flow_margin or 0.0)
                        + 0.12 * (current_fin.estimate_revision_score or 0.0)
                        + 0.12 * (current_fin.prior_surprise_score or 0.0)
                        + 0.08 * (current_fin.liquidity_ratio or 0.0)
                        - 0.12 * (current_fin.leverage_ratio or 0.0),
                    ),
                )
                valuation_score = valuation_gap_score(current_fin.valuation_multiple, current_fin.peer_median_multiple)
                industry_score, _ = template_specific_score(company.business_model_template, current_fin.kpi_blob)
            features = {
                "sentiment": _avg([segment.sentiment_score for segment in segments]),
                "uncertainty": _avg([segment.uncertainty_score for segment in segments]),
                "forward": _avg([segment.forward_looking_score for segment in segments]),
                "hawkish": _avg([segment.hawkish_dovish_score for segment in segments]),
                "catalyst_score": _avg(catalyst_scores),
                "q_and_a_ratio": q_and_a_ratio,
                "macro_hawkish": self._macro_before(document.published_at),
                "financial_quality": financial_quality,
                "valuation_score": valuation_score,
                "industry_score": industry_score,
                "is_earnings": 1.0 if "earnings" in document.event_type else 0.0,
                "is_sec_filing": 1.0 if document.source_type == "sec_filing" else 0.0,
                "is_press_release": 1.0 if document.source_type in {"press_release", "rss_feed"} else 0.0,
                "is_transcript": 1.0 if document.source_type == "transcript" else 0.0,
                "is_social": 1.0 if document.source_type == "reddit_post" else 0.0,
            }
            records.append(
                HistoricalModelRecord(
                    as_of=published_date,
                    features=features,
                    short_label=int(short_return > 0) if short_return is not None else None,
                    long_label=int(long_return > 0) if long_return is not None else None,
                    short_return=short_return,
                    long_return=long_return,
                    meta={"source_type": document.source_type, "title": document.title},
                )
            )
            events.append(
                {
                    "date": published_date.isoformat(),
                    "label": document.title[:48],
                    "source_type": document.source_type,
                    "sentiment": round(features["sentiment"], 4),
                    "uncertainty": round(features["uncertainty"], 4),
                    "short_return": None if short_return is None else round(short_return, 4),
                    "long_return": None if long_return is None else round(long_return, 4),
                }
            )

        return records, events[-8:]

    def _latest_document_with_segments(self, company: CompanyProfile) -> SourceDocument | None:
        documents = list(
            self.session.scalars(
                select(SourceDocument)
                .where(SourceDocument.company_id == company.id)
                .where(SourceDocument.published_at.is_not(None))
                .order_by(desc(SourceDocument.published_at))
                .limit(12)
            )
        )
        for document in documents:
            if document.segments:
                return document
        return None

    def _current_features(
        self,
        company: CompanyProfile,
        feature_payload: dict[str, Any],
    ) -> dict[str, float]:
        latest = self._latest_document_with_segments(company)
        if not latest or not latest.published_at or not latest.segments:
            return {
                "sentiment": float(feature_payload["text_sentiment"]),
                "uncertainty": float(feature_payload["text_uncertainty"]),
                "forward": float(feature_payload["text_forward"]),
                "hawkish": float(feature_payload["company_hawkish"]),
                "catalyst_score": float(feature_payload["catalyst_intensity"]),
                "q_and_a_ratio": 0.0,
                "macro_hawkish": float(feature_payload["macro_hawkish"]),
                "financial_quality": float(feature_payload["financial_quality"]),
                "valuation_score": float(feature_payload["valuation_score"]),
                "industry_score": float(feature_payload["industry_score"]),
                "is_earnings": 0.0,
                "is_sec_filing": 0.0,
                "is_press_release": 0.0,
                "is_transcript": 0.0,
                "is_social": 0.0,
            }

        segments = latest.segments
        q_and_a_ratio = (
            sum(1 for segment in segments if segment.section_label == "q_and_a") / len(segments)
            if segments
            else 0.0
        )
        catalyst_scores = [c.materiality_score for c in latest.catalysts]
        return {
            "sentiment": _avg([segment.sentiment_score for segment in segments]),
            "uncertainty": _avg([segment.uncertainty_score for segment in segments]),
            "forward": _avg([segment.forward_looking_score for segment in segments]),
            "hawkish": _avg([segment.hawkish_dovish_score for segment in segments]),
            "catalyst_score": _avg(catalyst_scores),
            "q_and_a_ratio": q_and_a_ratio,
            "macro_hawkish": self._macro_before(latest.published_at),
            "financial_quality": float(feature_payload["financial_quality"]),
            "valuation_score": float(feature_payload["valuation_score"]),
            "industry_score": float(feature_payload["industry_score"]),
            "is_earnings": 1.0 if "earnings" in (latest.event_type or "") else 0.0,
            "is_sec_filing": 1.0 if latest.source_type == "sec_filing" else 0.0,
            "is_press_release": 1.0 if latest.source_type in {"press_release", "rss_feed"} else 0.0,
            "is_transcript": 1.0 if latest.source_type == "transcript" else 0.0,
            "is_social": 1.0 if latest.source_type == "reddit_post" else 0.0,
        }

    def _latest_prediction(self, company: CompanyProfile, payload: dict[str, Any]) -> Prediction:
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
        self.session.add(prediction)
        return prediction

    def run(self, ticker: str, refresh_live: bool = True) -> dict[str, Any]:
        company = self.discovery.ensure_company(ticker)
        collection_log: list[dict[str, Any]] = []
        if refresh_live:
            collection_log = self._collect_live_sources(company)

        feature_payload = FeatureAssembler(self.session).build(company)
        heuristic = PredictionService(self.session).refresh_prediction(company.ticker)

        records, event_history = self._build_history(company, include_market_data=refresh_live)
        current_features = self._current_features(company, feature_payload)

        short_model = train_company_horizon(records, "short_label", current_features, label_horizon_periods=5)
        long_model = train_company_horizon(records, "long_label", current_features, label_horizon_periods=63)

        heuristic_short_prob = _probability_from_call(
            heuristic["short_term_call"],
            heuristic["short_term_confidence"],
        )
        heuristic_long_prob = _probability_from_call(
            heuristic["long_term_call"],
            heuristic["long_term_confidence"],
        )

        short_ml_weight = 0.6 if short_model["enabled"] else 0.0
        long_ml_weight = 0.6 if long_model["enabled"] else 0.0
        short_prob = round(
            (short_ml_weight * (short_model["probability"] or 0.5))
            + ((1 - short_ml_weight) * heuristic_short_prob),
            4,
        )
        long_prob = round(
            (long_ml_weight * (long_model["probability"] or 0.5))
            + ((1 - long_ml_weight) * heuristic_long_prob),
            4,
        )

        heuristic["short_term_call"] = _call_from_probability(short_prob)
        heuristic["long_term_call"] = _call_from_probability(long_prob)
        heuristic["short_term_confidence"] = round(
            min(0.97, abs(short_prob - 0.5) * 1.9 + (short_model["accuracy"] or 0.18)),
            4,
        )
        heuristic["long_term_confidence"] = round(
            min(0.97, abs(long_prob - 0.5) * 1.9 + (long_model["accuracy"] or 0.18)),
            4,
        )
        heuristic["short_term_expected_move"] = round((short_prob - 0.5) * 18, 4)
        heuristic["twelve_month_expected_alpha"] = round((long_prob - 0.5) * 34, 4)
        heuristic["bet_type"] = (
            "both"
            if heuristic["short_term_call"] == "bullish" and heuristic["long_term_call"] == "bullish"
            else "short-term only"
            if heuristic["short_term_call"] == "bullish"
            else "long-term only"
            if heuristic["long_term_call"] == "bullish"
            else "neither"
            if heuristic["short_term_call"] == "bearish" and heuristic["long_term_call"] == "bearish"
            else "conflicted"
        )
        heuristic["evidence"] = [
            *heuristic["evidence"][:4],
            *[
                {
                    "driver_type": "ml",
                    "source_ref": company.ticker,
                    "phrase_or_metric": driver["feature"],
                    "direction": driver["direction"],
                    "impact_score": driver["impact_score"],
                }
                for driver in short_model["top_drivers"][:2]
            ],
            *[
                {
                    "driver_type": "ml",
                    "source_ref": f"{company.ticker}-lt",
                    "phrase_or_metric": driver["feature"],
                    "direction": driver["direction"],
                    "impact_score": driver["impact_score"],
                }
                for driver in long_model["top_drivers"][:2]
            ],
        ]

        self._latest_prediction(company, heuristic)

        documents = list(self.session.scalars(select(SourceDocument).where(SourceDocument.company_id == company.id)))
        source_counts = dict(Counter(document.source_type for document in documents))
        macro_snapshot = self.session.scalar(select(MacroSnapshot).order_by(desc(MacroSnapshot.as_of)).limit(1))
        recent_catalysts = list(
            self.session.scalars(
                select(CorporateCatalyst)
                .where(CorporateCatalyst.company_id == company.id)
                .order_by(desc(CorporateCatalyst.published_at))
                .limit(5)
            )
        )

        summary = [
            f"{company.ticker} looks {heuristic['short_term_call']} into earnings with {_display_accuracy((short_model.get('holdout') or {}).get('accuracy'))} ML holdout accuracy.",
            f"The 6-12 month view is {heuristic['long_term_call']} with {company.business_model_template.replace('_', ' ')} comparables shaping the thesis.",
            (
                "The model expects the stock to rise after earnings."
                if heuristic["short_term_call"] == "bullish"
                else "The model expects the stock to dip after earnings."
                if heuristic["short_term_call"] == "bearish"
                else "The near-term setup looks mixed around earnings."
            ),
        ]

        return {
            "ticker": company.ticker,
            "name": company.name,
            "sector": company.sector,
            "industry": company.industry,
            "business_model_template": company.business_model_template,
            "next_earnings_date": company.next_earnings_date,
            "short_term_call": heuristic["short_term_call"],
            "long_term_call": heuristic["long_term_call"],
            "likely_post_earnings_move": (
                "rise"
                if heuristic["short_term_call"] == "bullish"
                else "dip"
                if heuristic["short_term_call"] == "bearish"
                else "flat"
            ),
            "short_term_confidence": heuristic["short_term_confidence"],
            "long_term_confidence": heuristic["long_term_confidence"],
            "short_term_expected_move": heuristic["short_term_expected_move"],
            "twelve_month_expected_alpha": heuristic["twelve_month_expected_alpha"],
            "bet_type": heuristic["bet_type"],
            "summary": summary,
            "collection_summary": collection_log,
            "source_counts": source_counts,
            "ml_validation": {
                "sample_size": short_model["sample_size"],
                "short_term": {
                    "cv": short_model.get("cv"),
                    "holdout": short_model.get("holdout"),
                },
                "long_term": {
                    "cv": long_model.get("cv"),
                    "holdout": long_model.get("holdout"),
                },
            },
            "graphs": {
                "accuracy": [
                    {
                        "label": "Short Holdout Acc",
                        "value": float(((short_model.get("holdout") or {}).get("accuracy") or 0.0)),
                        "tone": "positive",
                    },
                    {
                        "label": "Short CV ROC AUC",
                        "value": float(((short_model.get("cv") or {}).get("roc_auc") or 0.0)),
                        "tone": "positive",
                    },
                    {
                        "label": "Long Holdout Acc",
                        "value": float(((long_model.get("holdout") or {}).get("accuracy") or 0.0)),
                        "tone": "positive",
                    },
                    {
                        "label": "Long CV ROC AUC",
                        "value": float(((long_model.get("cv") or {}).get("roc_auc") or 0.0)),
                        "tone": "positive",
                    },
                ],
                "strength": [
                    {"label": "ST Confidence", "value": heuristic["short_term_confidence"], "tone": heuristic["short_term_call"]},
                    {"label": "LT Confidence", "value": heuristic["long_term_confidence"], "tone": heuristic["long_term_call"]},
                    {"label": "Expected Move", "value": abs(heuristic["short_term_expected_move"]) / 10.0, "tone": heuristic["short_term_call"]},
                    {"label": "12M Alpha", "value": abs(heuristic["twelve_month_expected_alpha"]) / 20.0, "tone": heuristic["long_term_call"]},
                ],
                "history": event_history,
                "coverage": [
                    {"label": source.replace("_", " "), "value": count, "tone": "neutral"}
                    for source, count in sorted(source_counts.items())
                ],
            },
            "macro_backdrop": {
                "effective_fed_funds_rate": getattr(macro_snapshot, "effective_fed_funds_rate", None),
                "curve_slope": getattr(macro_snapshot, "curve_slope", None),
                "market_regime_tag": getattr(macro_snapshot, "market_regime_tag", "unknown"),
            },
            "latest_catalysts": [
                {
                    "category": catalyst.category,
                    "materiality_score": catalyst.materiality_score,
                    "text_evidence": catalyst.text_evidence,
                }
                for catalyst in recent_catalysts
            ],
            "evidence": heuristic["evidence"][:8],
            "generated_at": utcnow_naive(),
        }
