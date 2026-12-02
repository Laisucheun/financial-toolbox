"""Valuation tools: cost of capital, multiples and peer ranking.

CAPM / WACC follow the pipeline's _compute_wacc (core/agents.py): Ke = Rf + β·ERP,
Kd = Rf + rating-implied OAS, WACC = We·Ke + Wd·Kd·(1 − t), weights from market cap and
balance-sheet debt. Data tools wrap the pipeline's market loaders.
"""

from __future__ import annotations

import os

from ._common import guarded, pipeline_root, safe_div


@guarded
def valuation_capm_cost_of_equity(risk_free_rate: float, beta: float, equity_risk_premium: float) -> dict:
    """Compute cost of equity with CAPM: risk-free rate + beta × equity risk premium.
    Use when: setting the discount rate for equity or the equity part of WACC.
    Logic: Ke = Rf + β × ERP.
    Inputs: risk_free_rate, equity_risk_premium as decimals; beta. Get the ERP from valuation_fetch_equity_risk_premium and the risk-free rate from macro_fred_series('DGS10').
    Returns: cost_of_equity (decimal).
    Related: valuation_wacc, valuation_fetch_equity_risk_premium, quant_beta.
    Source: pipeline logic (standalone)."""
    return {"cost_of_equity": risk_free_rate + beta * equity_risk_premium}


@guarded
def valuation_wacc(market_cap: float, total_debt: float, cost_of_equity: float,
                   pre_tax_cost_of_debt: float, tax_rate: float = 0.21) -> dict:
    """Compute the weighted average cost of capital (WACC) from market-value weights.
    Use when: discounting company cash flows (DCF) or setting a hurdle rate. Not meaningful for banks or insurers.
    Logic: We = MktCap/(MktCap + Debt), Wd = Debt/(MktCap + Debt); WACC = We·Ke + Wd·Kd·(1 − t); t falls back to 21% if outside (0, 50%].
    Inputs: market_cap, total_debt (same unit); cost_of_equity and pre_tax_cost_of_debt as decimals; tax_rate (default 21%; values outside 0–50% fall back to 21%).
    Returns: wacc, weight_equity, weight_debt, after_tax_cost_of_debt, tax_rate.
    Related: valuation_capm_cost_of_equity, bond_rating_implied_cost_of_debt, credit_is_derived_cost_of_debt.
    Source: pipeline logic (standalone)."""
    if not market_cap or market_cap <= 0:
        return {"error": "market_cap must be positive"}
    t = tax_rate if 0 < tax_rate <= 0.5 else 0.21
    cap = market_cap + (total_debt or 0.0)
    we, wd = market_cap / cap, (total_debt or 0.0) / cap
    kd_at = pre_tax_cost_of_debt * (1 - t)
    return {"wacc": we * cost_of_equity + wd * kd_at, "weight_equity": we, "weight_debt": wd,
            "after_tax_cost_of_debt": kd_at, "tax_rate": t}


@guarded
def valuation_multiples(price: float, diluted_shares: float, net_income: float | None = None,
                        book_equity: float | None = None, tangible_book: float | None = None,
                        total_debt: float = 0.0, cash: float = 0.0, minority_interest: float = 0.0,
                        preferred: float = 0.0, ebitda: float | None = None,
                        revenue: float | None = None) -> dict:
    """Compute market cap, enterprise value and valuation multiples: P/E, P/B, P/TBV, EV/EBITDA, EV/Sales.
    Use when: valuing a company relative to its earnings, book value or sales, or comparing with peers.
    Logic: MktCap = price × diluted shares; EV = MktCap + debt + minority + preferred − cash; EPS = NI/shares; P/E, P/B, P/TBV = MktCap ÷ NI / book / tangible book; EV/EBITDA, EV/Sales = EV ÷ EBITDA / revenue. A multiple is None when its denominator ≤ 0.
    Inputs: share price, diluted shares; optional net income, book equity, tangible book, total debt, cash, minority interest, preferred, EBITDA, revenue (same currency unit).
    Returns: market_cap, enterprise_value (mkt cap + debt + minority + preferred − cash), eps, pe, pb, p_tbv, ev_ebitda, ev_sales (None when the denominator is ≤ 0).
    Related: valuation_peer_percentile, valuation_fetch_peer_comparison.
    Source: pipeline logic (standalone)."""
    mcap = price * diluted_shares
    ev = mcap + (total_debt or 0) + (minority_interest or 0) + (preferred or 0) - (cash or 0)

    def pos(d):
        return d if d and d > 0 else None
    return {
        "market_cap": mcap, "enterprise_value": ev,
        "eps": safe_div(net_income, diluted_shares),
        "pe": safe_div(mcap, pos(net_income)), "pb": safe_div(mcap, pos(book_equity)),
        "p_tbv": safe_div(mcap, pos(tangible_book)), "ev_ebitda": safe_div(ev, pos(ebitda)),
        "ev_sales": safe_div(ev, pos(revenue)),
    }


@guarded
def valuation_peer_percentile(subject_value: float, peer_values: list[float], higher_is_better: bool = True) -> dict:
    """Rank one company's metric within a peer group: percentile, peer median and gap to median.
    Use when: you have a metric for the company and its peers and want to know where it stands.
    Logic: Percentile = share of peers below the subject × 100 (flipped to 100 − x when lower is better); peer median from the sorted list; vs_median = subject − median.
    Inputs: subject_value, peer_values (list); higher_is_better (true for ROE, false for P/E-style metrics where cheaper is better).
    Returns: percentile (0–100), peer_median, n_peers, vs_median.
    Related: valuation_fetch_peer_comparison, valuation_multiples.
    Source: pipeline logic (standalone)."""
    vals = sorted(v for v in peer_values if v is not None)
    if not vals:
        return {"error": "no peer values"}
    below = sum(1 for v in vals if v < subject_value)
    pct = below / len(vals) * 100
    n, mid = len(vals), len(vals) // 2
    median = vals[mid] if n % 2 else (vals[mid - 1] + vals[mid]) / 2
    return {"percentile": round(pct if higher_is_better else 100 - pct, 1), "peer_median": median,
            "n_peers": n, "vs_median": subject_value - median}


# ── Data tools (Equity Snapshot Pipeline) ──

@guarded
def valuation_fetch_equity_risk_premium() -> dict:
    """Fetch the current implied US equity risk premium published by Damodaran (NYU Stern).
    Use when: you need an ERP for CAPM / cost of equity.
    Logic: Downloads Damodaran's ERPbymonth.xlsx ('Last 12 months data', fallback 'Historical ERP'); uses a local cache if < 3 months old; falls back to cache, then a hard-coded value, if offline.
    Inputs: none. Downloads and caches Damodaran's monthly file; falls back to a recent hard-coded value if offline (as_of says so).
    Returns: equity_risk_premium (decimal), as_of.
    Related: valuation_capm_cost_of_equity, valuation_wacc.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from market.erp_fetcher import get_erp
    erp, label = get_erp()
    return {"equity_risk_premium": erp, "as_of": label}


@guarded
def valuation_fetch_peer_comparison(ticker: str) -> dict:
    """Fetch a company's industry peers and compare valuation and quality: P/E, EV/EBITDA, P/B, ROE, revenue growth.
    Use when: you need a peer table or relative-valuation context without supplying peers yourself.
    Logic: Peers = yfinance Industry(industryKey).top_companies (peers.csv fallback); P/E, EV/EBITDA, P/B, ROE, revenue growth from yfinance .info for subject and peers; peer median and percentile per metric (inverted for multiples so cheaper = higher); same-day SQLite cache.
    Inputs: ticker (peers auto-derived from Yahoo Finance industry data).
    Returns: peer list with metrics, peer medians and the company's percentile rank on each metric.
    Related: valuation_peer_percentile, valuation_multiples.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    root = pipeline_root()
    from market.peer_comparator import PeerComparisonLoader
    return PeerComparisonLoader(peers_csv_path=os.path.join(root, "peers.csv"),
                                db_path=os.path.join(root, "peer_metrics_cache.db")).fetch(ticker.upper())


@guarded
def valuation_fetch_analyst_targets(ticker: str) -> dict:
    """Fetch sell-side analyst price targets versus the current share price.
    Use when: you want consensus target prices or the implied upside / downside.
    Logic: yfinance Ticker.analyst_price_targets snapshot; upside_pct = (mean target − current)/current.
    Inputs: ticker.
    Returns: current, low, median, mean, high (price targets), upside_pct (to mean, decimal), fetched_date.
    Related: valuation_fetch_estimate_revisions.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from market.analyst_targets import AnalystTargetsLoader
    return AnalystTargetsLoader().fetch(ticker.upper())


@guarded
def valuation_fetch_estimate_revisions(ticker: str) -> dict:
    """Fetch how consensus EPS and revenue estimates have changed over the last 30, 60 and 90 days.
    Use when: checking whether analysts are revising forecasts up or down (earnings momentum).
    Logic: yfinance eps_trend (current vs 7/30/60/90 days ago) and revenue_estimate for current quarter, current year, next year; trend Rising / Falling if EPS moved > ±1% vs 90 days ago, else Stable.
    Inputs: ticker.
    Returns: per period (current / next quarter, current / next year): EPS and revenue consensus now vs 30 / 60 / 90 days ago, trend (Rising / Falling / Stable), pct_change.
    Related: valuation_fetch_analyst_targets.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from market.estimate_revisions import EstimateRevisionsLoader
    return EstimateRevisionsLoader().fetch(ticker.upper())
