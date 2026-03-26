from __future__ import annotations

from datetime import date

from earnings_tone_intelligence.services.collectors.base import BaseCollector


class MacroRateCollector(BaseCollector):
    def fetch_latest_snapshot(self) -> dict[str, object]:
        dff = self.fetch_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF")
        dgs2 = self.fetch_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2")
        dgs10 = self.fetch_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10")

        def latest_value(rows: list[dict[str, str]]) -> float | None:
            for row in reversed(rows):
                for key, item in row.items():
                    if "date" not in key.lower() and item not in {".", ""}:
                        return float(item)
            return None

        dff_value = latest_value(dff)
        dgs2_value = latest_value(dgs2)
        dgs10_value = latest_value(dgs10)
        curve = None
        if dgs10_value is not None and dgs2_value is not None:
            curve = dgs10_value - dgs2_value

        return {
            "as_of": date.today(),
            "effective_fed_funds_rate": dff_value,
            "two_year_yield": dgs2_value,
            "ten_year_yield": dgs10_value,
            "curve_slope": curve,
            "rate_volatility": abs(curve or 0.0) / 10.0,
            "market_regime_tag": "restrictive" if (dff_value or 0.0) >= 4.5 else "accommodative",
            "notes": {"source": "fredgraph"},
        }
