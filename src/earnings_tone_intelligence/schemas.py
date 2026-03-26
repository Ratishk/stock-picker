from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CompanyProfileCreate(BaseModel):
    ticker: str
    name: str
    sector: str
    industry: str
    business_model_template: str
    peer_group_id: str
    macro_sensitivity_tags: list[str] = Field(default_factory=list)
    valuation_framework: list[str] = Field(default_factory=list)
    cik: str | None = None
    ir_homepage: str | None = None
    news_url: str | None = None
    events_url: str | None = None
    transcript_provider: str | None = None
    next_earnings_date: date | None = None


class CompanyProfileRead(CompanyProfileCreate):
    id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class SourceDocumentRead(BaseModel):
    id: int
    ticker: str | None = None
    source_type: str
    event_type: str
    title: str
    canonical_url: str
    published_at: datetime | None
    fiscal_quarter: str | None

    model_config = ConfigDict(from_attributes=True)


class MacroEventRead(BaseModel):
    id: int
    event_type: str
    speaker: str | None
    title: str
    published_at: datetime | None
    hawkish_dovish_score: float
    market_regime_tag: str

    model_config = ConfigDict(from_attributes=True)


class CorporateCatalystRead(BaseModel):
    id: int
    category: str
    published_at: datetime | None
    materiality_score: float
    text_evidence: str

    model_config = ConfigDict(from_attributes=True)


class PredictionEvidence(BaseModel):
    driver_type: str
    source_ref: str
    phrase_or_metric: str
    direction: str
    impact_score: float


class PredictionRead(BaseModel):
    id: int
    ticker: str
    as_of: datetime
    earnings_date: date | None
    short_term_call: str
    short_term_confidence: float
    short_term_expected_move: float
    long_term_call: str
    long_term_confidence: float
    twelve_month_expected_alpha: float
    bet_type: str
    evidence: list[PredictionEvidence]

    model_config = ConfigDict(from_attributes=True)


class OverviewCard(BaseModel):
    label: str
    value: str
    tone: str


class CompanyOverview(BaseModel):
    ticker: str
    name: str
    sector: str
    industry: str
    business_model_template: str
    next_earnings_date: date | None
    short_term_call: str | None
    long_term_call: str | None
    short_term_confidence: float | None
    long_term_confidence: float | None
    bet_type: str | None


class DashboardOverview(BaseModel):
    generated_at: datetime
    summary_cards: list[OverviewCard]
    macro_backdrop: dict[str, Any]
    upcoming_earnings: list[CompanyOverview]
    latest_catalysts: list[dict[str, Any]]
    latest_macro_events: list[dict[str, Any]]
    highlighted_evidence: list[dict[str, Any]]
    backtest: dict[str, Any]


class ChartPoint(BaseModel):
    label: str
    value: float | int
    tone: str = "neutral"


class HistoryPoint(BaseModel):
    date: str
    label: str
    source_type: str
    sentiment: float
    uncertainty: float
    short_return: float | None
    long_return: float | None


class AnalysisAccuracyHorizon(BaseModel):
    accuracy: float | None
    precision: float | None
    recall: float | None
    roc_auc: float | None


class AnalysisGraphs(BaseModel):
    accuracy: list[ChartPoint]
    strength: list[ChartPoint]
    history: list[HistoryPoint]
    coverage: list[ChartPoint]


class TickerAnalysisRead(BaseModel):
    ticker: str
    name: str
    sector: str
    industry: str
    business_model_template: str
    next_earnings_date: date | None
    short_term_call: str
    long_term_call: str
    likely_post_earnings_move: str
    short_term_confidence: float
    long_term_confidence: float
    short_term_expected_move: float
    twelve_month_expected_alpha: float
    bet_type: str
    summary: list[str]
    collection_summary: list[dict[str, Any]]
    source_counts: dict[str, int]
    ml_validation: dict[str, Any]
    graphs: AnalysisGraphs
    macro_backdrop: dict[str, Any]
    latest_catalysts: list[dict[str, Any]]
    evidence: list[PredictionEvidence]
    generated_at: datetime
