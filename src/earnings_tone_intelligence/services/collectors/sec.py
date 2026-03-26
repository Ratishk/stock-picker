from __future__ import annotations

from collections.abc import Iterable

from earnings_tone_intelligence.services.collectors.base import BaseCollector


class SECCollector(BaseCollector):
    ticker_map_url = "https://www.sec.gov/files/company_tickers.json"

    def __init__(self) -> None:
        super().__init__()
        self.client.headers.update(
            {
                "Accept-Encoding": "gzip, deflate",
            }
        )

    def lookup_company_details(self, ticker: str) -> dict[str, str] | None:
        data = self.fetch_json(self.ticker_map_url)
        upper_ticker = ticker.upper()
        for entry in data.values():
            if entry["ticker"].upper() == upper_ticker:
                return {
                    "ticker": entry["ticker"].upper(),
                    "cik": str(entry["cik_str"]).zfill(10),
                    "name": entry["title"].title(),
                }
        return None

    def lookup_cik(self, ticker: str) -> str | None:
        details = self.lookup_company_details(ticker)
        return details["cik"] if details else None

    def fetch_recent_filings(
        self,
        ticker: str,
        limit: int = 5,
        forms: Iterable[str] = ("8-K", "10-Q", "10-K", "6-K"),
    ) -> list[dict[str, object]]:
        cik = self.lookup_cik(ticker)
        if not cik:
            return []
        submissions = self.fetch_json(f"https://data.sec.gov/submissions/CIK{cik}.json")
        recent = submissions.get("filings", {}).get("recent", {})
        collected: list[dict[str, object]] = []
        allowed_forms = set(forms)
        rows = zip(
            recent.get("form", []),
            recent.get("filingDate", []),
            recent.get("accessionNumber", []),
            recent.get("primaryDocument", []),
        )
        for form, filing_date, accession_number, primary_document in rows:
            if form not in allowed_forms:
                continue
            accession_compact = accession_number.replace("-", "")
            filing_url = (
                f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_compact}/{primary_document}"
            )
            try:
                text = self.fetch_text(filing_url)
            except Exception:
                text = ""
            collected.append(
                {
                    "source_type": "sec_filing",
                    "event_type": "earnings_filing" if form in {"8-K", "6-K"} else "periodic_filing",
                    "title": f"{ticker.upper()} {form} filed {filing_date}",
                    "canonical_url": filing_url,
                    "source_priority": 5,
                    "published_at": self.parse_datetime(filing_date),
                    "fiscal_quarter": None,
                    "speaker_map": {},
                    "raw_text": text[:25000],
                    "metadata_json": {"form": form, "accession_number": accession_number, "cik": cik},
                    "url_hash": self.hash_url(filing_url),
                }
            )
            if len(collected) >= limit:
                break
        return collected
