"""Bond, rates & credit-spread tools.

Rating → OAS mapping and FRED series mirror the pipeline (market/fred_client.py,
core/agents.py). Yield-spread / yield-curve tools come from fin-research-agent (MIT).
"""

from __future__ import annotations

import os

import requests

from ._common import guarded
from ._vendor.fin_research_agent import macro_data as _fra_macro
from ._vendor.fin_research_agent import quant_tools as _fra_quant

# FRED ICE BofA option-adjusted spread series by rating (S&P/Fitch and Moody's scales).
RATING_TO_FRED_SERIES = {
    **dict.fromkeys(["AAA", "AA+", "AA", "AA-", "Aaa", "Aa1", "Aa2", "Aa3"], "BAMLC0A2CAA"),
    **dict.fromkeys(["A+", "A", "A-", "A1", "A2", "A3"], "BAMLC0A3CA"),
    **dict.fromkeys(["BBB+", "BBB", "BBB-", "Baa1", "Baa2", "Baa3"], "BAMLC0A4CBBB"),
    **dict.fromkeys(["BB+", "BB", "BB-", "B+", "B", "B-", "Ba1", "Ba2", "Ba3", "B1", "B2", "B3"], "BAMLH0A0HYM2"),
}
SERIES_TIER = {"BAMLC0A2CAA": "AA", "BAMLC0A3CA": "A", "BAMLC0A4CBBB": "BBB",
               "BAMLH0A0HYM2": "HY (BB and below)"}


def _fred_latest(series_id: str) -> float | None:
    """Latest non-missing FRED observation as a decimal (FRED stores percent)."""
    key = os.environ.get("FRED_API_KEY", "")
    if not key:
        raise RuntimeError("FRED_API_KEY not set (free key: https://fred.stlouisfed.org/docs/api/api_key.html)")
    r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                     params={"series_id": series_id, "api_key": key, "sort_order": "desc",
                             "limit": 5, "file_type": "json"}, timeout=15)
    r.raise_for_status()
    for o in r.json().get("observations", []):
        if o.get("value") not in (None, "", "."):
            return float(o["value"]) / 100.0
    return None


@guarded
def bond_rating_to_oas_series(rating: str) -> dict:
    """Map a credit rating to its ICE BofA option-adjusted-spread (OAS) tier and FRED series ID.
    Use when: turning a rating into a credit spread for cost of debt or bond pricing.
    Logic: Dictionary map: AAA–AA- / Aaa–Aa3 → BAMLC0A2CAA (AA); A+–A- / A1–A3 → BAMLC0A3CA (A); BBB+–BBB- / Baa1–Baa3 → BAMLC0A4CBBB (BBB); BB+–B- / Ba1–B3 → BAMLH0A0HYM2 (HY).
    Inputs: rating on the S&P / Fitch scale ('BBB+') or Moody's scale ('Baa1'). AAA uses the AA series as a proxy.
    Returns: rating, fred_series, tier (AA, A, BBB or HY (BB and below)).
    Related: bond_fetch_all_oas_spreads, bond_rating_implied_cost_of_debt, credit_rating_lookup.
    Source: pipeline logic (standalone)."""
    sid = RATING_TO_FRED_SERIES.get(rating) or RATING_TO_FRED_SERIES.get(rating.upper())
    if not sid:
        return {"error": f"unknown rating '{rating}'"}
    return {"rating": rating, "fred_series": sid, "tier": SERIES_TIER[sid]}


@guarded
def bond_rating_implied_cost_of_debt(risk_free_rate: float, oas_spread: float, tax_rate: float = 0.21) -> dict:
    """Compute cost of debt from a risk-free rate plus a credit spread, before and after tax.
    Use when: building WACC or pricing debt for a rated company.
    Logic: Kd = Rf + OAS; after-tax Kd = Kd × (1 − tax rate).
    Inputs: risk_free_rate and oas_spread as decimals (0.042, 0.012); tax_rate (default 21%). Get the risk-free rate from macro_fred_series('DGS10') or bond_yield_curve_snapshot, and the spread from bond_fetch_all_oas_spreads.
    Returns: cost_of_debt, after_tax_cost_of_debt, tax_rate.
    Related: credit_is_derived_cost_of_debt, valuation_wacc, bond_rating_to_oas_series.
    Source: pipeline logic (standalone)."""
    kd = risk_free_rate + oas_spread
    return {"cost_of_debt": kd, "after_tax_cost_of_debt": kd * (1 - tax_rate), "tax_rate": tax_rate}






@guarded
def bond_fetch_all_oas_spreads() -> dict:
    """Fetch today's US corporate credit spreads (ICE BofA OAS) for the AA, A, BBB and high-yield tiers.
    Use when: you need a current credit spread, or to see how wide spreads are across ratings.
    Logic: For each of the 4 ICE BofA OAS series, reads the latest 5 FRED observations (newest first), takes the first non-missing value and divides by 100 (percent → decimal).
    Inputs: none. Needs FRED_API_KEY.
    Returns: {tier: spread as a decimal}, e.g. {"BBB": 0.0105}.
    Related: bond_rating_to_oas_series, bond_rating_implied_cost_of_debt.
    Source: pipeline logic (standalone)."""
    return {tier: _fred_latest(sid) for sid, tier in SERIES_TIER.items()}


@guarded
def bond_yield_spread(short_rate: float, long_rate: float) -> dict:
    """Compute a yield-curve spread (long minus short rate) and what it signals.
    Use when: checking curve slope or inversion, e.g. 10Y − 2Y or 10Y − 3M, as a recession signal.
    Logic: Spread (bps) = (long − short) × 100; inverted if < 0; signal: < −100bps deeply inverted, < 0 inverted, < 50 flat, else positive slope.
    Inputs: short_rate and long_rate in percent (4.5 = 4.5%).
    Returns: spread_bps, inverted (true/false), signal (plain-language reading).
    Related: bond_yield_curve_snapshot, macro_recession_indicators.
    Source: fin-research-agent."""
    return _fra_quant.compute_yield_spread(short_rate, long_rate)


@guarded
def bond_yield_curve_snapshot() -> dict:
    """Fetch the latest US Treasury yields (3M, 2Y, 5Y, 10Y, 30Y) and the 10Y−2Y and 10Y−3M spread series.
    Use when: you need current government bond yields, a risk-free rate, or the shape of the curve.
    Logic: Pulls the last 30 days of FRED TB3MS, DGS2, DGS5, DGS10, DGS30, T10Y2Y, T10Y3M and keeps the latest non-missing value of each.
    Inputs: none. Needs FRED_API_KEY.
    Returns: yields {series: value %, date, title}, fetched_date.
    Related: bond_yield_spread, macro_fred_series, valuation_capm_cost_of_equity.
    Source: fin-research-agent."""
    return _fra_macro.get_yield_curve_snapshot()
