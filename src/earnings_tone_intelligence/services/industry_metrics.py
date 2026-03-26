from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IndustryTemplate:
    name: str
    preferred_multiples: list[str]
    key_metrics: list[str]


REGISTRY = {
    "software_saas": IndustryTemplate(
        name="software_saas",
        preferred_multiples=["ev_revenue", "ev_ebitda"],
        key_metrics=["arr", "nrr", "rpo", "billings", "rule_of_40"],
    ),
    "semiconductors_hardware": IndustryTemplate(
        name="semiconductors_hardware",
        preferred_multiples=["ev_revenue", "ev_ebitda"],
        key_metrics=["gross_margin", "inventory_days", "capex_intensity", "bookings"],
    ),
    "retail_consumer": IndustryTemplate(
        name="retail_consumer",
        preferred_multiples=["ev_ebitda", "p_e"],
        key_metrics=["comp_sales", "inventory_turns", "markdown_pressure", "traffic"],
    ),
    "banks": IndustryTemplate(
        name="banks",
        preferred_multiples=["p_tbv", "p_e"],
        key_metrics=["nim", "cet1", "rotce", "charge_offs"],
    ),
    "insurance": IndustryTemplate(
        name="insurance",
        preferred_multiples=["p_b", "p_e"],
        key_metrics=["combined_ratio", "premium_growth", "reserve_development"],
    ),
    "reits": IndustryTemplate(
        name="reits",
        preferred_multiples=["p_ffo", "ev_ebitda"],
        key_metrics=["ffo_growth", "occupancy", "lease_spreads"],
    ),
    "biotech_pharma": IndustryTemplate(
        name="biotech_pharma",
        preferred_multiples=["ev_revenue", "price_sales"],
        key_metrics=["cash_runway", "rd_intensity", "pipeline_events"],
    ),
}


def get_template(name: str) -> IndustryTemplate:
    return REGISTRY.get(name, IndustryTemplate(name=name, preferred_multiples=["p_e"], key_metrics=[]))


def template_specific_score(template_name: str, kpi_blob: dict[str, float] | None) -> tuple[float, list[str]]:
    kpi_blob = kpi_blob or {}
    score = 0.0
    evidence: list[str] = []

    if template_name == "semiconductors_hardware":
        inventory_days = kpi_blob.get("inventory_days")
        ai_mix = kpi_blob.get("ai_mix")
        if inventory_days is not None and inventory_days < 100:
            score += 0.18
            evidence.append("inventory days remain controlled")
        if ai_mix is not None and ai_mix > 0.5:
            score += 0.16
            evidence.append("AI mix supports sustained demand")
    elif template_name == "banks":
        cet1 = kpi_blob.get("cet1")
        charge_offs = kpi_blob.get("charge_offs")
        if cet1 is not None and cet1 > 0.13:
            score += 0.16
            evidence.append("capital ratios remain strong")
        if charge_offs is not None and charge_offs < 0.01:
            score += 0.12
            evidence.append("credit losses remain contained")
    elif template_name == "reits":
        occupancy = kpi_blob.get("occupancy")
        lease_spreads = kpi_blob.get("lease_spreads")
        if occupancy is not None and occupancy > 0.95:
            score += 0.17
            evidence.append("occupancy remains high")
        if lease_spreads is not None and lease_spreads > 0.2:
            score += 0.14
            evidence.append("lease spreads remain healthy")
    elif template_name == "software_saas":
        rule_of_40 = kpi_blob.get("rule_of_40")
        nrr = kpi_blob.get("nrr")
        if rule_of_40 is not None and rule_of_40 > 0.4:
            score += 0.18
            evidence.append("rule of 40 remains above threshold")
        if nrr is not None and nrr > 1.05:
            score += 0.12
            evidence.append("net revenue retention remains strong")

    return max(-1.0, min(1.0, score)), evidence

