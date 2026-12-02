"""Earnings-quality tools (from fin-research-agent's earnings_quality_tools.py, MIT), built on SEC XBRL data."""

from __future__ import annotations

from ._common import guarded
from ._vendor.fin_research_agent import earnings_quality_tools as eq


@guarded
def earnings_quality_sbc(ticker: str) -> dict:
    """Measure share-based compensation (SBC) as a share of revenue and gross profit over 3 years.
    Use when: checking how much employee stock pay dilutes shareholders or flatters cash flow (common in tech).
    Logic: SEC XBRL ShareBasedCompensation, Revenues (or RevenueFromContractWithCustomer…) and GrossProfit from the last 3 10-Ks, matched by fiscal year; SBC % of revenue and of gross profit; flag on the latest year: > 15% red, > 8% watch, else clean.
    Inputs: ticker (US SEC filer).
    Returns: yearly SBC, % of revenue, % of gross profit, trend, flag (clean / watch > 8% / red flag > 15% of revenue).
    Related: earnings_quality_gaap_vs_nongaap, earnings_quality_accruals.
    Source: fin-research-agent."""
    return eq.get_sbc_analysis(ticker)


@guarded
def earnings_quality_gaap_vs_nongaap(ticker: str) -> dict:
    """Fetch 3 years of the GAAP lines companies usually add back in non-GAAP earnings.
    Use when: estimating how far 'adjusted' earnings sit above GAAP earnings.
    Logic: Pulls the usual add-back lines from SEC XBRL for the last 3 annual periods: NetIncomeLoss, OperatingIncomeLoss, ShareBasedCompensation, R&D, RestructuringCharges, DepreciationDepletionAndAmortization. No adjustment is computed.
    Inputs: ticker (US SEC filer).
    Returns: net income, operating income, SBC, R&D, restructuring charges, D&A by year (SEC XBRL).
    Related: earnings_quality_sbc, earnings_quality_accruals.
    Source: fin-research-agent."""
    return eq.get_gaap_vs_nongaap_gap(ticker)


@guarded
def earnings_quality_accruals(ticker: str) -> dict:
    """Measure earnings quality: the accruals ratio and how much profit turns into cash.
    Use when: testing whether reported profit is backed by cash (high accruals = lower quality).
    Logic: From SEC XBRL per fiscal year: accruals ratio = (NI − OCF) / total assets × 100; FCF = OCF − |capex|; cash conversion = FCF / NI; flag: > 5% red, > 2% watch.
    Inputs: ticker (US SEC filer).
    Returns: accruals_by_year [{fiscal_year, net_income, operating_cash_flow, free_cash_flow, accruals_ratio_pct, fcf_to_net_income, flag}].
    Related: earnings_quality_gaap_vs_nongaap, equity_free_cash_flow.
    Source: fin-research-agent."""
    return eq.get_accruals_analysis(ticker)


@guarded
def earnings_quality_deferred_revenue(ticker: str) -> dict:
    """Fetch the trend in deferred revenue (cash collected before it is earned).
    Use when: analysing subscription / SaaS companies, where growing deferred revenue signals future sales.
    Logic: SEC XBRL DeferredRevenueCurrent and Revenues for the last 4 years, matched by year; deferred revenue % of revenue.
    Inputs: ticker (US SEC filer).
    Returns: deferred_revenue_trend [{fiscal_year, deferred_revenue, total_revenue, deferred_as_pct_revenue}].
    Related: earnings_quality_accruals, equity_growth.
    Source: fin-research-agent."""
    return eq.get_deferred_revenue_trend(ticker)


@guarded
def earnings_quality_goodwill(ticker: str) -> dict:
    """Measure goodwill as a share of total assets, an indicator of write-down (impairment) risk.
    Use when: a company has grown by acquisition and you want to know how much of its asset base is goodwill.
    Logic: SEC XBRL Goodwill, IntangibleAssetsNetExcludingGoodwill and Assets per year; goodwill % of assets and (goodwill + intangibles) % of assets; flag: goodwill > 50% red, > 30% watch.
    Inputs: ticker (US SEC filer).
    Returns: goodwill_analysis [{fiscal_year, goodwill, intangibles_excl_goodwill, total_assets, goodwill_pct_assets, total_intangibles_pct_assets, flag}].
    Related: valuation_multiples (P/TBV), credit_altman_z_score.
    Source: fin-research-agent."""
    return eq.get_goodwill_analysis(ticker)

