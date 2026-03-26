from __future__ import annotations
from urllib.parse import quote_plus

import feedparser

from earnings_tone_intelligence.services.collectors.base import BaseCollector


class RSSCollector(BaseCollector):
    def fetch_feed(self, feed_url: str, limit: int = 10) -> list[dict[str, object]]:
        parsed = feedparser.parse(feed_url)
        collected: list[dict[str, object]] = []
        for entry in parsed.entries[:limit]:
            link = entry.get("link")
            if not link:
                continue
            summary = entry.get("summary", "")
            raw_text = summary
            try:
                if len(summary) < 500:
                    raw_text = self.fetch_text(link)
            except Exception:
                raw_text = summary
            collected.append(
                {
                    "source_type": "rss_feed",
                    "event_type": "news_update",
                    "title": entry.get("title", "RSS Item"),
                    "canonical_url": link,
                    "source_priority": 30,
                    "published_at": self.parse_datetime(entry.get("published")),
                    "speaker_map": {},
                    "raw_text": raw_text[:25000],
                    "metadata_json": {"feed_url": feed_url},
                    "url_hash": self.hash_url(link),
                }
            )
        return collected

    def search_google_news(self, query: str, limit: int = 10) -> list[dict[str, object]]:
        feed_url = (
            "https://news.google.com/rss/search?q="
            f"{quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
        )
        return self.fetch_feed(feed_url, limit=limit)
