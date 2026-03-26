from __future__ import annotations

import csv
import hashlib
import io
from datetime import datetime

import httpx
from dateutil import parser as date_parser

from earnings_tone_intelligence.config import get_settings
from earnings_tone_intelligence.services.parsing import html_to_text


class BaseCollector:
    def __init__(self) -> None:
        settings = get_settings()
        self.client = httpx.Client(
            timeout=settings.request_timeout_seconds,
            headers={
                "User-Agent": settings.sec_user_agent,
                "Accept-Language": "en-US,en;q=0.9",
            },
            follow_redirects=True,
        )

    def fetch_text(self, url: str) -> str:
        response = self.client.get(url)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "html" in content_type.lower():
            return html_to_text(response.text)
        return response.text

    def fetch_json(self, url: str) -> dict:
        response = self.client.get(url)
        response.raise_for_status()
        return response.json()

    def fetch_csv(self, url: str) -> list[dict[str, str]]:
        response = self.client.get(url)
        response.raise_for_status()
        reader = csv.DictReader(io.StringIO(response.text))
        return [row for row in reader]

    def hash_url(self, url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    def parse_datetime(self, value: str | int | float | None) -> datetime | None:
        if value in (None, ""):
            return None
        if isinstance(value, (int, float)):
            return datetime.utcfromtimestamp(value)
        return date_parser.parse(value)
