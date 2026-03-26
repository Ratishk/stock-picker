from __future__ import annotations

import math
import re
from dataclasses import dataclass

from earnings_tone_intelligence.services.parsing import normalize_whitespace, split_sentences, tokenize


POSITIVE_WORDS = {
    "accelerate",
    "beat",
    "confident",
    "durable",
    "expand",
    "growth",
    "improve",
    "momentum",
    "opportunity",
    "record",
    "resilient",
    "strong",
    "support",
    "upside",
}
NEGATIVE_WORDS = {
    "challenging",
    "decline",
    "delay",
    "headwind",
    "pressure",
    "risk",
    "slow",
    "soft",
    "volatile",
    "weaker",
}
UNCERTAINTY_WORDS = {
    "cautious",
    "could",
    "depends",
    "may",
    "monitoring",
    "prudent",
    "uncertain",
    "watching",
}
FORWARD_WORDS = {
    "expect",
    "guide",
    "next",
    "outlook",
    "pipeline",
    "plan",
    "visibility",
    "year",
}
GUIDANCE_UP_WORDS = {"raise", "raised", "improve", "narrow", "upside"}
GUIDANCE_DOWN_WORDS = {"cut", "lower", "lowered", "withdraw", "caution"}
HAWKISH_WORDS = {"inflation", "restrictive", "higher", "patient", "stall", "tight", "above"}
DOVISH_WORDS = {"progress", "cooling", "moderated", "easing", "supportive", "lower"}
CATALYST_KEYWORDS = {
    "merger": ["merger", "acquisition", "divestiture", "takeover"],
    "partnership": ["partnership", "alliance", "joint venture", "strategic agreement"],
    "customer_win": ["customer", "contract", "award", "deployment", "supply agreement"],
    "financing": ["offering", "debt", "refinancing", "repurchase", "buyback"],
    "leadership": ["appointed", "resigned", "chief executive", "chief financial officer"],
    "restructuring": ["restructuring", "cost reduction", "layoff", "realignment"],
}


@dataclass
class TextMetrics:
    token_count: int
    sentiment_score: float
    uncertainty_score: float
    forward_looking_score: float
    hawkish_dovish_score: float
    guidance_signal: float


class TextFeatureExtractor:
    speaker_pattern = re.compile(r"^(?P<speaker>[A-Z][A-Za-z .'\-&]{2,50}):\s*(?P<body>.+)$")

    def analyze_text(self, text: str) -> TextMetrics:
        tokens = tokenize(text)
        token_count = max(len(tokens), 1)
        positive = sum(1 for token in tokens if token in POSITIVE_WORDS)
        negative = sum(1 for token in tokens if token in NEGATIVE_WORDS)
        uncertainty = sum(1 for token in tokens if token in UNCERTAINTY_WORDS)
        forward = sum(1 for token in tokens if token in FORWARD_WORDS)
        hawkish = sum(1 for token in tokens if token in HAWKISH_WORDS)
        dovish = sum(1 for token in tokens if token in DOVISH_WORDS)
        guidance_up = sum(1 for token in tokens if token in GUIDANCE_UP_WORDS)
        guidance_down = sum(1 for token in tokens if token in GUIDANCE_DOWN_WORDS)
        return TextMetrics(
            token_count=token_count,
            sentiment_score=(positive - negative) / token_count,
            uncertainty_score=uncertainty / token_count,
            forward_looking_score=forward / token_count,
            hawkish_dovish_score=(hawkish - dovish) / token_count,
            guidance_signal=(guidance_up - guidance_down) / token_count,
        )

    def score_hawkish_dovish(self, text: str) -> float:
        return self.analyze_text(text).hawkish_dovish_score

    def segment_document(self, raw_text: str) -> list[dict[str, object]]:
        text = normalize_whitespace(raw_text)
        if not text:
            return []

        segments: list[dict[str, object]] = []
        for sentence in split_sentences(text):
            speaker = None
            body = sentence
            speaker_match = self.speaker_pattern.match(sentence)
            if speaker_match:
                speaker = speaker_match.group("speaker")
                body = speaker_match.group("body")
            metrics = self.analyze_text(body)
            segments.append(
                {
                    "segment_type": "sentence",
                    "speaker": speaker,
                    "section_label": "q_and_a" if speaker else "narrative",
                    "text": body,
                    "token_count": metrics.token_count,
                    "sentiment_score": metrics.sentiment_score,
                    "uncertainty_score": metrics.uncertainty_score,
                    "forward_looking_score": metrics.forward_looking_score,
                    "hawkish_dovish_score": metrics.hawkish_dovish_score,
                    "guidance_signal": metrics.guidance_signal,
                }
            )
        return segments

    def classify_catalyst(self, text: str) -> tuple[str, float]:
        lowered = text.lower()
        best_category = "general"
        best_score = 0.0
        for category, keywords in CATALYST_KEYWORDS.items():
            hits = sum(lowered.count(keyword) for keyword in keywords)
            if hits > 0:
                score = min(1.0, 0.25 * hits + 0.15)
                if score > best_score:
                    best_category = category
                    best_score = score
        return best_category, best_score

    def logistic(self, value: float) -> float:
        return 1.0 / (1.0 + math.exp(-value))

