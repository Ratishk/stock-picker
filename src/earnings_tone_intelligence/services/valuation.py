from __future__ import annotations


def bounded(value: float, lower: float = -1.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def valuation_gap_score(valuation_multiple: float | None, peer_median_multiple: float | None) -> float:
    if not valuation_multiple or not peer_median_multiple:
        return 0.0
    gap = (peer_median_multiple - valuation_multiple) / peer_median_multiple
    return bounded(gap)

