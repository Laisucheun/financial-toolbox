"""Equity fundamentals: profitability, returns, growth, efficiency, cash flow and dividends.

Formulas follow the pipeline's FundamentalAgent and dividend analysis (core/agents.py).
Series inputs are lists ordered **newest first** (e.g. [FY25, FY24, FY23]).
Data tools wrap the pipeline's company, ownership, insider and short-interest loaders.
"""

from __future__ import annotations

import os

from ._common import edgar_identity, guarded, num, pipeline_root, safe_div


@guarded
def equity_margins(revenue: float, gross_profit: float | None = None, operating_income: float | None = None,
                   ebitda: float | None = None, net_income: float | None = None,
                   free_cash_flow: float | None = None) -> dict:
    """Compute profitability margins: gross, operating, EBITDA, net and free-cash-flow margin.
    Use when: analysing how much of each sale becomes profit or cash.
    Logic: Each margin = line item / revenue. Gross margin is dropped (with a note) if it equals operating margin (not reported separately) or exceeds 100%.
    Inputs: revenue; optional gross profit, operating income, EBITDA, net income, free cash flow (same unit).
    Returns: gross_margin, operating_margin, ebitda_margin, net_margin, fcf_margin (decimals), note. Gross margin is None when it equals operating margin (not reported separately) or exceeds 100% (data error).
    Related: equity_returns, equity_growth, credit_red_flags.
    Source: pipeline logic (standalone)."""
    gm = safe_div(gross_profit, revenue)
    om = safe_div(operating_income, revenue)
    note = None
    if gm is not None and om is not None and round(gm, 4) == round(om, 4):
        gm, note = None, "gross margin not reported separately (equals operating margin)"
    elif gm is not None and gm > 1.0:
        gm, note = None, "gross margin > 100% (tag overflow)"
    return {"gross_margin": gm, "operating_margin": om, "ebitda_margin": safe_div(ebitda, revenue),
            "net_margin": safe_div(net_income, revenue), "fcf_margin": safe_div(free_cash_flow, revenue),
            "note": note}


@guarded
def equity_returns(net_income: float, total_assets: float, equity: float,
                   equity_prior: float | None = None, operating_income: float | None = None,
                   total_debt: float | None = None, tax_rate: float = 0.21) -> dict:
    """Compute return on equity (ROE), return on assets (ROA) and a return on invested capital (ROIC) proxy.
    Use when: judging how efficiently a company turns capital into profit.
    Logic: ROE = NI / average equity (equity only if no prior; None if ≤ 0); ROA = NI / total assets; ROIC proxy = OI × (1 − t) / (equity + debt), or / total assets when equity ≤ 0 or no debt.
    Inputs: net income, total assets, equity; optional prior-year equity (ROE then uses average equity), operating income and total debt (for ROIC), tax_rate (default 21%).
    Returns: roe (None if equity ≤ 0), roa, roic_proxy (operating income × (1 − tax) / (equity + debt), or / total assets when equity ≤ 0).
    Related: equity_margins, equity_efficiency.
    Source: pipeline logic (standalone)."""
    avg_eq = (equity + equity_prior) / 2 if equity_prior else equity
    roe = safe_div(net_income, avg_eq) if avg_eq and avg_eq > 0 else None
    roic = None
    if operating_income is not None and total_assets:
        ic = (equity + total_debt) if (equity and equity > 0 and total_debt) else total_assets
        roic = safe_div(operating_income * (1 - tax_rate), ic)
    return {"roe": roe, "roa": safe_div(net_income, total_assets), "roic_proxy": roic}


@guarded
def equity_growth(values: list[float | None]) -> dict:
    """Compute year-on-year growth and the compound annual growth rate (CAGR) of any metric over several years.
    Use when: measuring growth in revenue, earnings, dividends or any series.
    Logic: YoY % = (cur − prev)/|prev| × 100, skipped if prev is 0 / missing or the sign flips; CAGR = (newest / oldest)^(1/(n−1)) − 1 over valid values, needs ≥ 3 and both ends > 0.
    Inputs: values ordered newest first, e.g. [FY25, FY24, FY23]. YoY is skipped across a sign change or from zero; CAGR needs ≥ 3 values and a positive start and end.
    Returns: yoy_pct (list, newest first), cagr (decimal), n_years.
    Related: equity_operating_leverage, equity_dividend_analysis.
    Source: pipeline logic (standalone)."""
    vals = [num(v) for v in values]
    yoy = []
    for cur, prev in zip(vals, vals[1:]):
        ok = cur is not None and prev not in (None, 0) and (cur >= 0) == (prev >= 0)
        yoy.append((cur - prev) / abs(prev) * 100 if ok else None)
    valid = [v for v in vals if v is not None]
    cagr = None
    if len(valid) >= 3 and valid[-1] > 0 and valid[0] > 0:
        cagr = (valid[0] / valid[-1]) ** (1 / (len(valid) - 1)) - 1
    return {"yoy_pct": yoy, "cagr": cagr, "n_years": max(len(valid) - 1, 0)}


@guarded
def equity_operating_leverage(revenue_now: float, revenue_prior: float,
                              operating_income_now: float, operating_income_prior: float,
                              distortion_threshold: float = 15.0) -> dict:
    """Compute the degree of operating leverage: % change in operating income per 1% change in revenue.
    Use when: assessing how sensitive profits are to sales, or explaining a profit swing.
    Logic: DOL = (%Δ operating income, on |prior OI|) ÷ (%Δ revenue); non_representative = |DOL| > threshold.
    Inputs: revenue and operating income for this year and the prior year; distortion_threshold (default 15x).
    Returns: operating_leverage, non_representative (true when |ratio| > threshold — the margin swung on a low base).
    Related: equity_growth, equity_margins, credit_red_flags.
    Source: pipeline logic (standalone)."""
    dr = safe_div(revenue_now - revenue_prior, revenue_prior)
    do = safe_div(operating_income_now - operating_income_prior,
                  abs(operating_income_prior) if operating_income_prior else None)
    if dr in (None, 0) or do is None:
        return {"operating_leverage": None}
    ratio = do / dr
    return {"operating_leverage": ratio, "non_representative": abs(ratio) > distortion_threshold}


@guarded
def equity_efficiency(revenue: float, total_assets: float, cogs: float | None = None,
                      inventory: float | None = None) -> dict:
    """Compute asset and inventory efficiency: asset turnover, inventory turnover and days sales of inventory (DSI).
    Use when: checking how hard assets work or how long stock sits before it sells.
    Logic: Asset turnover = revenue / total assets; inventory turnover = COGS / inventory; DSI = inventory / COGS × 365 (only when both > 0).
    Inputs: revenue, total assets; optional COGS and inventory (same unit).
    Returns: asset_turnover, inventory_turnover, dsi_days (inventory metrics are None when inventory ≤ 0 or COGS ≤ 0).
    Related: equity_returns, equity_margins.
    Source: pipeline logic (standalone)."""
    inv_ok = cogs is not None and inventory is not None and inventory > 0 and cogs > 0
    return {"asset_turnover": safe_div(revenue, total_assets),
            "inventory_turnover": safe_div(cogs, inventory) if inv_ok else None,
            "dsi_days": inventory / cogs * 365 if inv_ok else None}


@guarded
def equity_free_cash_flow(operating_cash_flow: float, capital_expenditures: float,
                          acquisitions: float = 0.0, market_cap: float | None = None,
                          enterprise_value: float | None = None) -> dict:
    """Compute free cash flow (operating cash flow − capex) and FCF yield.
    Use when: measuring the cash a company generates after investment, or valuing it on cash flow.
    Logic: FCF = OCF − |capex|; FCF ex-acquisitions = FCF − |acquisitions|; FCF yield = FCF / market cap; FCF/EV = FCF / EV.
    Inputs: operating cash flow, capital expenditures (sign ignored); optional acquisitions, market cap, enterprise value.
    Returns: free_cash_flow, fcf_ex_acquisitions, fcf_yield (FCF / market cap), fcf_to_ev.
    Related: equity_margins, equity_dividend_analysis, valuation_multiples.
    Source: pipeline logic (standalone)."""
    fcf = operating_cash_flow - abs(capital_expenditures)
    return {"free_cash_flow": fcf, "fcf_ex_acquisitions": fcf - abs(acquisitions or 0.0),
            "fcf_yield": safe_div(fcf, market_cap), "fcf_to_ev": safe_div(fcf, enterprise_value)}


@guarded
def equity_dividend_analysis(dividends_paid: list[float | None], diluted_shares: list[float | None],
                             net_income: list[float | None], payout_base: list[float | None],
                             payout_base_label: str = "FCF") -> dict:
    """Analyse a dividend record: dividend per share, growth streak, CAGR, payout ratios, coverage and a 0–100 safety score.
    Use when: judging whether a dividend is sustainable and growing.
    Logic: Per year: DPS = dividends / shares; payout = dividends / base and / NI; coverage = base / dividends. Streak = consecutive YoY DPS rises from newest; CAGR over all years. Score starts at 50: +20 payout < 50%, +10 < 75%, −10 > 90%, −20 > 100%; +15 streak ≥ 5, +10 ≥ 3; +10 CAGR > 5%, +5 > 3%; −10 latest cut; −20 no dividends; clamped 0–100.
    Inputs: lists ordered newest first, same length: dividends paid, diluted shares, net income, payout base (FCF by default; AFFO for REITs; net income for banks); payout_base_label to name the base.
    Returns: dps, dps_yoy_pct, consecutive_growth_years, dps_cagr_pct, payout ratios (%), dividend_coverage, dividend_safety_score (higher = safer).
    Related: equity_free_cash_flow, equity_growth.
    Source: pipeline logic (standalone)."""
    n = len(dividends_paid)
    dps, pr_base, pr_earn, cover = [], [], [], []
    for i in range(n):
        div, sh = num(dividends_paid[i]), num(diluted_shares[i])
        ni, base = num(net_income[i]), num(payout_base[i])
        dps.append(div / sh if (div and sh and sh > 0) else None)
        pr_base.append(div / base * 100 if (div and base and base > 0) else None)
        pr_earn.append(div / ni * 100 if (div and ni and ni > 0) else None)
        cover.append(base / div if (div and div > 0 and base and base > 0) else None)
    yoy = [((dps[i] - dps[i + 1]) / abs(dps[i + 1]) * 100 if (dps[i] is not None and dps[i + 1]) else None)
           for i in range(n - 1)] + [None]
    streak = 0
    for g in yoy[:-1]:
        if g is not None and g > 0:
            streak += 1
        else:
            break
    cagr = None
    if n >= 2 and all(d is not None and d > 0 for d in dps):
        cagr = ((dps[0] / dps[-1]) ** (1 / (n - 1)) - 1) * 100
    score = 50
    pr = pr_base[0] if n else None
    if pr is not None:
        score += (20 if pr < 50 else 0) + (10 if pr < 75 else 0) - (10 if pr > 90 else 0) - (20 if pr > 100 else 0)
    score += (15 if streak >= 5 else 0) + (10 if streak >= 3 else 0)
    if cagr is not None:
        score += (10 if cagr > 5 else 0) + (5 if cagr > 3 else 0)
    if yoy and yoy[0] is not None and yoy[0] < 0:
        score -= 10
    if not any(num(d) for d in dividends_paid):
        score -= 20
    return {"dps": dps, "dps_yoy_pct": yoy, "consecutive_growth_years": streak, "dps_cagr_pct": cagr,
            f"payout_ratio_{payout_base_label.lower()}_pct": pr_base, "payout_ratio_earnings_pct": pr_earn,
            "dividend_coverage": cover, "dividend_safety_score": max(0, min(100, score)),
            "note": "Streak and CAGR are bounded by the periods supplied, not the full public history."}


# ── Data tools (Equity Snapshot Pipeline) ──

@guarded
def equity_fetch_company_overview(ticker: str) -> dict:
    """Fetch a company's business description and a breakdown of revenue by segment.
    Use when: you need to know what a company does and where its revenue comes from.
    Logic: Business summary from yfinance .info longBusinessSummary; segment revenue from the latest 10-K's dimensional XBRL via edgartools (experimental, best effort).
    Inputs: ticker.
    Returns: summary (business description from Yahoo Finance), segments and period (best-effort from SEC XBRL; may be missing).
    Related: pipeline_equity_snapshot.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from financials.company_overview import CompanyOverviewLoader
    return CompanyOverviewLoader().fetch(ticker.upper())


@guarded
def equity_fetch_insider_transactions(ticker: str, lookback_days: int = 90) -> dict:
    """Fetch open-market insider buying and selling (SEC Form 4) for a US company.
    Use when: checking whether directors and officers are buying or selling their own shares.
    Logic: Parses SEC Form 4 filings in the lookback window with edgartools; counts open-market buys / sells only (option exercises, RSU vesting, gifts ignored); net value = buys − sells; cluster buying = ≥ 3 distinct non-10b5-1 buyers. Cached in SQLite.
    Inputs: ticker; lookback_days (default 90).
    Returns: buy_count, sell_count, buy_value, sell_value, net_value, cluster_buying (≥ 3 insiders bought), transactions [{date, insider_name, position, transaction BUY/SELL, shares, price, value}].
    Related: equity_fetch_institutional_ownership, equity_fetch_short_interest.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    root = pipeline_root()
    import edgar
    edgar.set_identity(edgar_identity())
    from ingestion.insider_transactions import InsiderTransactionLoader
    return InsiderTransactionLoader(db_path=os.path.join(root, "insider_transactions.db")).fetch(
        ticker.upper(), lookback_days=lookback_days)


@guarded
def equity_fetch_institutional_ownership(ticker: str) -> dict:
    """Fetch the largest institutional shareholders (13-F holders) and how holdings changed.
    Use when: checking who owns the stock and whether big funds are adding or trimming.
    Logic: yfinance snapshot of the top-10 institutional holders, % institutional and % insider; stored per run in SQLite so 1-year and 3-year changes in shares and % can be computed once history exists.
    Inputs: ticker.
    Returns: top holders with shares and % held, plus changes versus snapshots stored on earlier calls.
    Related: equity_fetch_insider_transactions, equity_fetch_short_interest.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    root = pipeline_root()
    from ingestion.ownership_loader import OwnershipLoader
    return OwnershipLoader(db_path=os.path.join(root, "ownership_history.db")).fetch(ticker.upper())


@guarded
def equity_fetch_short_interest(ticker: str) -> dict:
    """Fetch current short interest for a stock: shares sold short, % of float and days to cover.
    Use when: gauging bearish positioning or squeeze risk.
    Logic: yfinance .info FINRA fields: sharesShort, shortPercentOfFloat, shortRatio (= days to cover); history kept in SQLite.
    Inputs: ticker.
    Returns: the current short-interest snapshot (stored locally on each call to build a history).
    Related: equity_fetch_institutional_ownership, technical_fetch_price_context.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    root = pipeline_root()
    from ingestion.short_interest_loader import ShortInterestLoader
    return ShortInterestLoader(db_path=os.path.join(root, "short_interest_history.db")).fetch(ticker.upper())
