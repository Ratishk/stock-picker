from __future__ import annotations

from datetime import date

from earnings_tone_intelligence.config import get_settings
from earnings_tone_intelligence.services.collectors.base import BaseCollector


class PriceCollector(BaseCollector):
    alpha_vantage_url = "https://www.alphavantage.co/query"

    def __init__(self) -> None:
        super().__init__()
        self.alpha_vantage_api_key = get_settings().alpha_vantage_api_key

    def _from_alpha_vantage(self, symbol: str) -> list[dict[str, float | date]]:
        if not self.alpha_vantage_api_key:
            return []
        response = self.client.get(
            self.alpha_vantage_url,
            params={
                "function": "TIME_SERIES_DAILY_ADJUSTED",
                "symbol": symbol.upper(),
                "outputsize": "full",
                "apikey": self.alpha_vantage_api_key,
            },
        )
        response.raise_for_status()
        payload = response.json()
        series = payload.get("Time Series (Daily)", {})
        rows: list[dict[str, float | date]] = []
        for day, values in series.items():
            rows.append(
                {
                    "date": date.fromisoformat(day),
                    "close": float(values["5. adjusted close"]),
                }
            )
        return sorted(rows, key=lambda row: row["date"])

    def _from_stooq(self, symbol: str) -> list[dict[str, float | date]]:
        rows = self.fetch_csv(f"https://stooq.com/q/d/l/?s={symbol.lower()}.us&i=d")
        history: list[dict[str, float | date]] = []
        for row in rows:
            if not row.get("Date") or not row.get("Close"):
                continue
            history.append(
                {
                    "date": date.fromisoformat(row["Date"]),
                    "close": float(row["Close"]),
                }
            )
        return history

    def fetch_history(self, symbol: str) -> list[dict[str, float | date]]:
        try:
            history = self._from_alpha_vantage(symbol)
            if history:
                return history
        except Exception:
            pass
        return self._from_stooq(symbol)
