from __future__ import annotations

from earnings_tone_intelligence.config import get_settings
from earnings_tone_intelligence.services.collectors.base import BaseCollector


class AlphaVantageCollector(BaseCollector):
    base_url = "https://www.alphavantage.co/query"

    def __init__(self) -> None:
        super().__init__()
        self.api_key = get_settings().alpha_vantage_api_key

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _query(self, **params: str) -> dict:
        if not self.api_key:
            return {}
        params["apikey"] = self.api_key
        response = self.client.get(self.base_url, params=params)
        response.raise_for_status()
        return response.json()

    def fetch_company_overview(self, symbol: str) -> dict:
        return self._query(function="OVERVIEW", symbol=symbol.upper())

    def fetch_earnings(self, symbol: str) -> dict:
        return self._query(function="EARNINGS", symbol=symbol.upper())

