from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.models import (
    CompanyProfile,
    CorporateCatalyst,
    DocumentSegment,
    MacroEvent,
    SourceDocument,
)
from earnings_tone_intelligence.services.text_features import TextFeatureExtractor


class IngestionService:
    def __init__(self, session: Session):
        self.session = session
        self.extractor = TextFeatureExtractor()

    def _find_document(self, url_hash: str) -> SourceDocument | None:
        return self.session.scalar(select(SourceDocument).where(SourceDocument.url_hash == url_hash))

    def ingest_documents(
        self,
        documents: list[dict[str, object]],
        company: CompanyProfile | None = None,
    ) -> list[SourceDocument]:
        stored: list[SourceDocument] = []
        for payload in documents:
            existing = self._find_document(str(payload["url_hash"]))
            if existing:
                stored.append(existing)
                continue

            document = SourceDocument(
                company_id=company.id if company else None,
                source_type=str(payload["source_type"]),
                event_type=str(payload["event_type"]),
                title=str(payload["title"]),
                canonical_url=str(payload["canonical_url"]),
                source_priority=int(payload.get("source_priority", 50)),
                published_at=payload.get("published_at"),
                fiscal_quarter=payload.get("fiscal_quarter"),
                speaker_map=payload.get("speaker_map") or {},
                raw_text=str(payload["raw_text"]),
                metadata_json=payload.get("metadata_json") or {},
                url_hash=str(payload["url_hash"]),
            )
            self.session.add(document)
            self.session.flush()

            for ordinal, segment in enumerate(self.extractor.segment_document(document.raw_text), start=1):
                self.session.add(
                    DocumentSegment(
                        document_id=document.id,
                        ordinal=ordinal,
                        segment_type=str(segment["segment_type"]),
                        section_label=segment.get("section_label"),
                        speaker=segment.get("speaker"),
                        text=str(segment["text"]),
                        token_count=int(segment["token_count"]),
                        sentiment_score=float(segment["sentiment_score"]),
                        uncertainty_score=float(segment["uncertainty_score"]),
                        forward_looking_score=float(segment["forward_looking_score"]),
                        hawkish_dovish_score=float(segment["hawkish_dovish_score"]),
                    )
                )

            category, score = self.extractor.classify_catalyst(document.raw_text)
            if company and category != "general":
                self.session.add(
                    CorporateCatalyst(
                        company_id=company.id,
                        document_id=document.id,
                        category=category,
                        published_at=document.published_at,
                        materiality_score=score,
                        related_filing=document.metadata_json.get("form"),
                        text_evidence=document.raw_text[:240],
                    )
                )

            if document.source_type in {"fed_speech", "macro_event"} or document.event_type.startswith("macro"):
                self.session.add(
                    MacroEvent(
                        document_id=document.id,
                        event_type=document.event_type,
                        speaker=document.speaker_map.get("speaker") if document.speaker_map else "Jerome Powell",
                        title=document.title,
                        published_at=document.published_at,
                        hawkish_dovish_score=self.extractor.score_hawkish_dovish(document.raw_text),
                        rate_context=document.metadata_json.get("rate_context", {}),
                        market_regime_tag=document.metadata_json.get("market_regime_tag", "neutral"),
                    )
                )

            stored.append(document)
        return stored

