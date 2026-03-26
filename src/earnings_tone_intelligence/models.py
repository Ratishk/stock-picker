from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from earnings_tone_intelligence.db import Base
from earnings_tone_intelligence.time_utils import utcnow_naive


class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    cik: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sector: Mapped[str] = mapped_column(String(128))
    industry: Mapped[str] = mapped_column(String(128))
    business_model_template: Mapped[str] = mapped_column(String(128))
    peer_group_id: Mapped[str] = mapped_column(String(128))
    macro_sensitivity_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    valuation_framework: Mapped[list[str]] = mapped_column(JSON, default=list)
    ir_homepage: Mapped[str | None] = mapped_column(String(500), nullable=True)
    news_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    events_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    transcript_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    next_earnings_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow_naive,
        onupdate=utcnow_naive,
    )

    documents: Mapped[list["SourceDocument"]] = relationship(back_populates="company")
    financial_snapshots: Mapped[list["FinancialSnapshot"]] = relationship(back_populates="company")
    catalysts: Mapped[list["CorporateCatalyst"]] = relationship(back_populates="company")
    predictions: Mapped[list["Prediction"]] = relationship(back_populates="company")


class SourceDocument(Base):
    __tablename__ = "source_documents"
    __table_args__ = (UniqueConstraint("url_hash", name="uq_source_documents_url_hash"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("company_profiles.id"), nullable=True, index=True)
    source_type: Mapped[str] = mapped_column(String(64), index=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(500))
    canonical_url: Mapped[str] = mapped_column(String(1000))
    source_priority: Mapped[int] = mapped_column(Integer, default=50)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    fiscal_quarter: Mapped[str | None] = mapped_column(String(32), nullable=True)
    speaker_map: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    raw_text: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    url_hash: Mapped[str] = mapped_column(String(64))

    company: Mapped["CompanyProfile | None"] = relationship(back_populates="documents")
    segments: Mapped[list["DocumentSegment"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    macro_events: Mapped[list["MacroEvent"]] = relationship(back_populates="document")
    catalysts: Mapped[list["CorporateCatalyst"]] = relationship(back_populates="document")


class DocumentSegment(Base):
    __tablename__ = "document_segments"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("source_documents.id"), index=True)
    segment_type: Mapped[str] = mapped_column(String(32), default="sentence")
    ordinal: Mapped[int] = mapped_column(Integer)
    section_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    speaker: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int] = mapped_column(Integer, default=0)
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    uncertainty_score: Mapped[float] = mapped_column(Float, default=0.0)
    forward_looking_score: Mapped[float] = mapped_column(Float, default=0.0)
    hawkish_dovish_score: Mapped[float] = mapped_column(Float, default=0.0)
    embedding_json: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)

    document: Mapped["SourceDocument"] = relationship(back_populates="segments")


class FinancialSnapshot(Base):
    __tablename__ = "financial_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company_profiles.id"), index=True)
    as_of: Mapped[date] = mapped_column(Date, index=True)
    fiscal_quarter: Mapped[str] = mapped_column(String(32))
    revenue_growth: Mapped[float | None] = mapped_column(Float, nullable=True)
    eps_growth: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    free_cash_flow_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    leverage_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimate_revision_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    prior_surprise_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    valuation_multiple: Mapped[float | None] = mapped_column(Float, nullable=True)
    peer_median_multiple: Mapped[float | None] = mapped_column(Float, nullable=True)
    kpi_blob: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    company: Mapped["CompanyProfile"] = relationship(back_populates="financial_snapshots")


class MacroSnapshot(Base):
    __tablename__ = "macro_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, unique=True, index=True)
    effective_fed_funds_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    two_year_yield: Mapped[float | None] = mapped_column(Float, nullable=True)
    ten_year_yield: Mapped[float | None] = mapped_column(Float, nullable=True)
    curve_slope: Mapped[float | None] = mapped_column(Float, nullable=True)
    rate_volatility: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_regime_tag: Mapped[str] = mapped_column(String(64), default="neutral")
    notes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class MacroEvent(Base):
    __tablename__ = "macro_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("source_documents.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    speaker: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(String(500))
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    hawkish_dovish_score: Mapped[float] = mapped_column(Float, default=0.0)
    rate_context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    market_regime_tag: Mapped[str] = mapped_column(String(64), default="neutral")

    document: Mapped["SourceDocument | None"] = relationship(back_populates="macro_events")


class CorporateCatalyst(Base):
    __tablename__ = "corporate_catalysts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company_profiles.id"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("source_documents.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    materiality_score: Mapped[float] = mapped_column(Float, default=0.0)
    related_filing: Mapped[str | None] = mapped_column(String(64), nullable=True)
    text_evidence: Mapped[str] = mapped_column(Text)

    company: Mapped["CompanyProfile"] = relationship(back_populates="catalysts")
    document: Mapped["SourceDocument | None"] = relationship(back_populates="catalysts")


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company_profiles.id"), index=True)
    as_of: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive, index=True)
    earnings_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    short_term_call: Mapped[str] = mapped_column(String(32))
    short_term_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    short_term_expected_move: Mapped[float] = mapped_column(Float, default=0.0)
    long_term_call: Mapped[str] = mapped_column(String(32))
    long_term_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    twelve_month_expected_alpha: Mapped[float] = mapped_column(Float, default=0.0)
    bet_type: Mapped[str] = mapped_column(String(32))
    evidence_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    company: Mapped["CompanyProfile"] = relationship(back_populates="predictions")
