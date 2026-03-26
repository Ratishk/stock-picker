from __future__ import annotations

from datetime import datetime, time

from bs4 import BeautifulSoup
from dateutil import parser

from earnings_tone_intelligence.services.collectors.base import BaseCollector


class FedSpeechCollector(BaseCollector):
    speeches_url = "https://www.federalreserve.gov/newsevents/speeches-testimony.htm"

    def _parse_published_at(self, url: str) -> datetime | None:
        try:
            html = self.client.get(url).text
        except Exception:
            return None
        soup = BeautifulSoup(html, "html.parser")

        # Prefer explicit <time datetime="...">
        time_tag = soup.find("time")
        if time_tag and time_tag.get("datetime"):
            try:
                dt = parser.parse(time_tag["datetime"])
                if isinstance(dt, datetime):
                    return dt.replace(tzinfo=None)
            except Exception:
                pass

        # Fallback: meta tags commonly used for publish time
        for meta_key in ("article:published_time", "og:updated_time"):
            meta = soup.find("meta", attrs={"property": meta_key})
            if meta and meta.get("content"):
                try:
                    dt = parser.parse(meta["content"])
                    if isinstance(dt, datetime):
                        return dt.replace(tzinfo=None)
                except Exception:
                    continue

        # Last resort: try to parse a visible date string
        for selector in (".article__time", ".speech__date", ".panel__time", ".time"):
            node = soup.select_one(selector)
            if node:
                text = node.get_text(" ", strip=True)
                if text:
                    try:
                        dt = parser.parse(text, fuzzy=True)
                        if isinstance(dt, datetime):
                            return dt.replace(tzinfo=None)
                    except Exception:
                        pass

        return None

    def fetch_recent_speeches(self, limit: int = 5) -> list[dict[str, object]]:
        index_html = self.client.get(self.speeches_url).text
        soup = BeautifulSoup(index_html, "html.parser")
        collected: list[dict[str, object]] = []
        seen: set[str] = set()
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if "/newsevents/" not in href:
                continue
            if "/speech/" not in href and "/testimony/" not in href:
                continue
            absolute_url = href if href.startswith("http") else f"https://www.federalreserve.gov{href}"
            if absolute_url in seen:
                continue
            seen.add(absolute_url)
            try:
                text = self.fetch_text(absolute_url)
            except Exception:
                continue
            title = anchor.get_text(" ", strip=True) or "Fed remarks"
            published_at = self._parse_published_at(absolute_url)
            if published_at is not None and published_at.time() == time.min:
                # If only a date was extracted, anchor at midday local to avoid midnight edge cases.
                published_at = published_at.replace(hour=12)
            collected.append(
                {
                    "source_type": "fed_speech",
                    "event_type": "macro_speech",
                    "title": title,
                    "canonical_url": absolute_url,
                    "source_priority": 3,
                    "published_at": published_at,
                    "speaker_map": {"speaker": "Federal Reserve"},
                    "raw_text": text[:25000],
                    "metadata_json": {"origin": "fed"},
                    "url_hash": self.hash_url(absolute_url),
                }
            )
            if len(collected) >= limit:
                break
        return collected

