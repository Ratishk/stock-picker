from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from earnings_tone_intelligence.models import CompanyProfile, FinancialSnapshot
from earnings_tone_intelligence.services.collectors.alpha_vantage import AlphaVantageCollector
from earnings_tone_intelligence.services.collectors.sec import SECCollector
from earnings_tone_intelligence.services.industry_metrics import get_template


def _infer_template(sector: str, industry: str) -> str:
    text = f"{sector} {industry}".lower()
    if "software" in text or "saas" in text:
        return "software_saas"
    if "semiconductor" in text or "chip" in text or "hardware" in text:
        return "semiconductors_hardware"
    if "retail" in text or "consumer" in text:
        return "retail_consumer"
    if "bank" in text:
        return "banks"
    if "insurance" in text:
        return "insurance"
    if "reit" in text or "real estate" in text:
        return "reits"
    if "biotech" in text or "pharma" in text or "pharmaceutical" in text:
        return "biotech_pharma"
    return "general_equity"


def _infer_macro_tags(template_name: str) -> list[str]:
    mapping = {
        "software_saas": ["rates", "enterprise_spend"],
        "semiconductors_hardware": ["rates", "capex", "supply_chain"],
        "retail_consumer": ["consumer_spend", "inflation", "rates"],
        "banks": ["rates", "credit", "yield_curve"],
        "insurance": ["rates", "catastrophe_risk"],
        "reits": ["rates", "occupancy", "financing"],
        "biotech_pharma": ["rates", "funding", "regulatory"],
    }
    return mapping.get(template_name, ["macro"])


class CompanyDiscoveryService:
    def __init__(self, session: Session):
        self.session = session
        self.sec = SECCollector()
        self.alpha = AlphaVantageCollector()

    def _upsert_financial_snapshot(self, company: CompanyProfile, overview: dict, earnings: dict) -> None:
        if not overview:
            return
        latest_quarter = overview.get("LatestQuarter")
        as_of = date.fromisoformat(latest_quarter) if latest_quarter else date.today()
        quarterly = earnings.get("quarterlyEarnings", []) if earnings else []
        latest_earnings = quarterly[0] if quarterly else {}
        prior_earnings = quarterly[1] if len(quarterly) > 1 else {}

        def _float(value: object) -> float | None:
            if value in (None, "", "None"):
                return None
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        reported_eps = _float(latest_earnings.get("reportedEPS"))
        prior_eps = _float(prior_earnings.get("reportedEPS"))
        eps_growth = None
        if reported_eps is not None and prior_eps not in (None, 0):
            eps_growth = (reported_eps - prior_eps) / abs(prior_eps)

        valuation_multiple = _float(overview.get("PERatio")) or _float(overview.get("EVToRevenue"))
        existing = self.session.scalar(
            select(FinancialSnapshot)
            .where(FinancialSnapshot.company_id == company.id)
            .where(FinancialSnapshot.as_of == as_of)
        )
        payload = {
            "company_id": company.id,
            "as_of": as_of,
            "fiscal_quarter": latest_earnings.get("fiscalDateEnding", str(as_of)),
            "revenue_growth": _float(overview.get("QuarterlyRevenueGrowthYOY")),
            "eps_growth": eps_growth or _float(overview.get("QuarterlyEarningsGrowthYOY")),
            "gross_margin": _float(overview.get("GrossProfitTTM")),
            "free_cash_flow_margin": _float(overview.get("ProfitMargin")),
            "leverage_ratio": _float(overview.get("DebtToEquity")),
            "liquidity_ratio": _float(overview.get("CurrentRatio")),
            "estimate_revision_score": _float(latest_earnings.get("surprisePercentage")),
            "prior_surprise_score": _float(prior_earnings.get("surprisePercentage")),
            "valuation_multiple": valuation_multiple,
            "peer_median_multiple": valuation_multiple,
            "kpi_blob": {
                "beta": _float(overview.get("Beta")),
                "analyst_target_price": _float(overview.get("AnalystTargetPrice")),
            },
        }
        if existing:
            for key, value in payload.items():
                setattr(existing, key, value)
        else:
            self.session.add(FinancialSnapshot(**payload))

        next_earnings = latest_earnings.get("reportedDate")
        if next_earnings:
            company.next_earnings_date = date.fromisoformat(next_earnings) + timedelta(days=90)

    def ensure_company(self, ticker: str) -> CompanyProfile:
        symbol = ticker.upper()
        existing = self.session.scalar(select(CompanyProfile).where(CompanyProfile.ticker == symbol))
        if existing:
            return existing

        sec_details = self.sec.lookup_company_details(symbol)
        if not sec_details:
            raise ValueError(f"Ticker {symbol} could not be resolved")

        overview = self.alpha.fetch_company_overview(symbol) if self.alpha.enabled else {}
        earnings = self.alpha.fetch_earnings(symbol) if self.alpha.enabled else {}
        sector = overview.get("Sector") or "Unknown"
        industry = overview.get("Industry") or "Unknown"
        template_name = _infer_template(sector, industry)
        template = get_template(template_name)

        company = CompanyProfile(
            ticker=symbol,
            name=overview.get("Name") or sec_details["name"],
            cik=sec_details["cik"],
            sector=sector,
            industry=industry,
            business_model_template=template_name,
            peer_group_id=industry.lower().replace(" ", "_") if industry != "Unknown" else symbol.lower(),
            macro_sensitivity_tags=_infer_macro_tags(template_name),
            valuation_framework=template.preferred_multiples,
            ir_homepage=overview.get("OfficialSite"),
            news_url=overview.get("OfficialSite"),
            events_url=overview.get("OfficialSite"),
            transcript_provider="alpha_vantage" if self.alpha.enabled else None,
            next_earnings_date=None,
        )
        self.session.add(company)
        self.session.flush()

        self._upsert_financial_snapshot(company, overview, earnings)
        return company
