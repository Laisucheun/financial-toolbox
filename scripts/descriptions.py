"""One-off helper: the structured description (docstring) for every tool.

Each description follows the same shape so an LLM can pick the right tool quickly:
  line 1   what it does (one sentence)
  Use when the situation that calls for it
  Logic    the formula or method, step by step
  Inputs   units, ordering, where to get them
  Returns  the keys that come back
  Related  neighbouring tools
  Source   pipeline logic (standalone) / pipeline (needs EQUITY_PIPELINE_PATH) / fin-research-agent

Apply with: python scripts/descriptions.py   (rewrites the docstrings in src/financial_toolbox/*.py)
"""

D = {}

# ── credit ────────────────────────────────────────────────────────────────────
D["credit_altman_z_score"] = """Compute the Altman Z-score, a bankruptcy-risk score for a non-financial company, and its zone.
Use when: judging a company's distress / default risk from its balance sheet and income statement.
Logic: Z = 1.2·(WC/TA) + 1.4·(RE/TA) + 3.3·(EBIT/TA) + 0.6·(MVE/TL) + 1.0·(Sales/TA); zone: Z > 2.99 Safe, > 1.81 Grey, else Distress. Errors if TA or TL ≤ 0.
Inputs: working capital, retained earnings, EBIT, market value of equity, total liabilities, revenue, total assets — all in the same currency unit. Not valid for banks, insurers, E&P producers or regulated utilities.
Returns: z_score, zone (Safe > 2.99, Grey zone 1.81–2.99, Distress zone < 1.81), the five weighted components. It is a score, not a probability.
Related: credit_red_flags, credit_liquidity_ratios, credit_leverage_ratios.
Source: pipeline logic (standalone)."""

D["credit_liquidity_ratios"] = """Compute short-term liquidity: current ratio, quick ratio, cash ratio and working capital.
Use when: checking whether a company can meet obligations due within a year.
Logic: Current = CA/CL; Quick = (CA − Inventory)/CL; Cash = (Cash + ST investments)/CL (only if cash given); Working capital = CA − CL.
Inputs: current assets, current liabilities; optional inventory, cash and short-term investments (same currency unit).
Returns: current_ratio, quick_ratio ((CA − inventory) / CL), cash_ratio ((cash + ST investments) / CL), working_capital.
Related: credit_leverage_ratios, credit_red_flags, credit_altman_z_score.
Source: pipeline logic (standalone)."""

D["credit_leverage_ratios"] = """Compute leverage and debt-service ratios: D/E, debt-to-capital, net debt/EBITDA and interest coverage.
Use when: assessing how indebted a company is and whether earnings cover interest.
Logic: Net debt = Debt − Cash; D/E = Debt/Equity (equity > 0); Debt/Capital = Debt/(Debt + Equity); Net debt/EBITDA (EBITDA > 0); Coverage = EBIT/|Interest|.
Inputs: total debt; optional equity, EBITDA, cash, EBIT, interest expense (sign ignored). Same currency unit.
Returns: debt_to_equity (None if equity ≤ 0), debt_to_capital, net_debt, net_debt_to_ebitda, interest_coverage (EBIT / interest).
Related: credit_liquidity_ratios, credit_red_flags, credit_fetch_debt_schedule.
Source: pipeline logic (standalone)."""

D["credit_is_derived_cost_of_debt"] = """Estimate a company's blended cost of debt from its own financials: interest expense / average total debt.
Use when: no credit rating is available, or to cross-check a rating-implied cost of debt.
Logic: Average debt = (Debt_begin + Debt_end)/2; Kd = |Interest expense| / Average debt.
Inputs: annual interest expense, total debt at the start and end of the year (same unit).
Returns: cost_of_debt (decimal), average_debt.
Related: bond_rating_implied_cost_of_debt, valuation_wacc.
Source: pipeline logic (standalone)."""

D["credit_debt_maturity_profile"] = """Analyse a debt maturity schedule: maturity wall, weighted-average maturity (WAM) and refinancing-risk flags.
Use when: checking refinancing risk — whether a lot of debt falls due in one year or a short window.
Logic: Sort buckets by year; % = amount / max(total debt, Σ buckets); WAM = Σ(years from filing × amount)/Σ amount for buckets 1–30 yrs out; flag any year ≥ 25% and the first rolling 3-year window ≥ 45% ('thereafter' excluded).
Inputs: maturities as {year label: amount}, e.g. {"2027": 500, "2028": 300, "thereafter": 1200}; total debt; the filing year (WAM is measured from it).
Returns: maturity_wall (amount and % per year), wam_years, maturity_flags (any year ≥ 25% of debt; any 3-year window ≥ 45%).
Related: credit_fetch_debt_schedule (gets the schedule), credit_fetch_debt_note.
Source: pipeline logic (standalone)."""

D["credit_red_flags"] = """Screen a company's metrics against red-flag thresholds and explain each breach in plain language.
Use when: summarising what looks risky after computing ratios (liquidity, leverage, coverage, distress, margins, growth, valuation).
Logic: Compares each supplied metric with its threshold (defaults merged with overrides): CR < 1.0, D/E > 3.0 or rising vs prior, coverage < 2.0, Altman Z < 1.81 (distress) / ≤ 2.99 (grey), GM drop > 500bps, revenue CAGR < 0, net margin < 0, |op leverage| > 15, EV/EBITDA > 30, P/E > 45; writes one sentence per breach.
Inputs: metrics dict with any of current_ratio, de_ratio, de_ratio_prior, interest_coverage, altman_z, gross_margin, gross_margin_prior, revenue_cagr, net_margin (decimals), operating_leverage, ev_ebitda, pe_current, period (e.g. 'FY25'); optional thresholds to override the defaults (current ratio 1.0x, D/E 3.0x, coverage 2.0x, gross-margin drop 500bps, EV/EBITDA 30x, P/E 45x, operating leverage 15x).
Returns: flags (list of sentences with value, threshold and consequence), count, thresholds_used.
Related: credit_altman_z_score, credit_liquidity_ratios, credit_leverage_ratios, equity_margins.
Source: pipeline logic (standalone)."""

D["credit_fetch_debt_schedule"] = """Fetch a US-listed company's debt data from SEC XBRL: total, current and non-current debt, maturity schedule and interest expense.
Use when: you need real debt figures or a maturity schedule for a US filer.
Logic: SEC XBRL companyfacts for the 10-K at filing_date; tag waterfall: debt LongTermDebt → lease obligations → NotesPayable; maturities Y1–Y5 + thereafter; interest InterestExpense → InterestExpenseDebt → InterestPaidNet. Values in USD millions.
Inputs: ticker; filing_date of the 10-K as 'YYYY-MM-DD' (find it with filings_recent).
Returns: total_debt_m, current_debt_m, noncurrent_debt_m, maturities {year: millions}, interest_expense_m, source.
Related: credit_debt_maturity_profile (analyse the schedule), credit_fetch_debt_note, credit_leverage_ratios.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["credit_fetch_debt_note"] = """Parse the debt note of a company's latest 10-K into individual borrowings.
Use when: you need tranche-level detail (coupon, maturity, size) or a weighted-average interest rate.
Logic: edgartools finds the debt note in the latest 10-K by title; regexes for 7 note layouts extract tranches (name, stated / effective rate) and the maturity table; totals debt, weights the effective rate by size, picks the nearest maturity.
Inputs: ticker (US SEC filer).
Returns: tranches, maturities, total_debt_m, wtd_avg_rate, nearest_maturity, source.
Related: credit_fetch_debt_schedule, credit_debt_maturity_profile.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["credit_rating_lookup"] = """Look up a company's credit ratings (S&P, Moody's, Fitch) and outlook.
Use when: you need a rating to pick a credit spread or describe credit quality.
Logic: Looks the ticker up in the pipeline's ratings.csv (manually maintained); returns None/'N/A' fields and logs a warning when missing.
Inputs: ticker. Reads the pipeline's manually maintained ratings.csv, so ratings can be stale — check as_of_date.
Returns: sp_rating, moodys_rating, fitch_rating, outlook, as_of_date (None / 'N/A' when not listed).
Related: bond_rating_to_oas_series, bond_rating_implied_cost_of_debt.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

# ── bond ──────────────────────────────────────────────────────────────────────
D["bond_rating_to_oas_series"] = """Map a credit rating to its ICE BofA option-adjusted-spread (OAS) tier and FRED series ID.
Use when: turning a rating into a credit spread for cost of debt or bond pricing.
Logic: Dictionary map: AAA–AA- / Aaa–Aa3 → BAMLC0A2CAA (AA); A+–A- / A1–A3 → BAMLC0A3CA (A); BBB+–BBB- / Baa1–Baa3 → BAMLC0A4CBBB (BBB); BB+–B- / Ba1–B3 → BAMLH0A0HYM2 (HY).
Inputs: rating on the S&P / Fitch scale ('BBB+') or Moody's scale ('Baa1'). AAA uses the AA series as a proxy.
Returns: rating, fred_series, tier (AA, A, BBB or HY (BB and below)).
Related: bond_fetch_all_oas_spreads, bond_rating_implied_cost_of_debt, credit_rating_lookup.
Source: pipeline logic (standalone)."""

D["bond_rating_implied_cost_of_debt"] = """Compute cost of debt from a risk-free rate plus a credit spread, before and after tax.
Use when: building WACC or pricing debt for a rated company.
Logic: Kd = Rf + OAS; after-tax Kd = Kd × (1 − tax rate).
Inputs: risk_free_rate and oas_spread as decimals (0.042, 0.012); tax_rate (default 21%). Get the risk-free rate from macro_fred_series('DGS10') or bond_yield_curve_snapshot, and the spread from bond_fetch_all_oas_spreads.
Returns: cost_of_debt, after_tax_cost_of_debt, tax_rate.
Related: credit_is_derived_cost_of_debt, valuation_wacc, bond_rating_to_oas_series.
Source: pipeline logic (standalone)."""

D["bond_fetch_all_oas_spreads"] = """Fetch today's US corporate credit spreads (ICE BofA OAS) for the AA, A, BBB and high-yield tiers.
Use when: you need a current credit spread, or to see how wide spreads are across ratings.
Logic: For each of the 4 ICE BofA OAS series, reads the latest 5 FRED observations (newest first), takes the first non-missing value and divides by 100 (percent → decimal).
Inputs: none. Needs FRED_API_KEY.
Returns: {tier: spread as a decimal}, e.g. {"BBB": 0.0105}.
Related: bond_rating_to_oas_series, bond_rating_implied_cost_of_debt.
Source: pipeline logic (standalone)."""

D["bond_yield_spread"] = """Compute a yield-curve spread (long minus short rate) and what it signals.
Use when: checking curve slope or inversion, e.g. 10Y − 2Y or 10Y − 3M, as a recession signal.
Logic: Spread (bps) = (long − short) × 100; inverted if < 0; signal: < −100bps deeply inverted, < 0 inverted, < 50 flat, else positive slope.
Inputs: short_rate and long_rate in percent (4.5 = 4.5%).
Returns: spread_bps, inverted (true/false), signal (plain-language reading).
Related: bond_yield_curve_snapshot, macro_recession_indicators.
Source: fin-research-agent."""

D["bond_yield_curve_snapshot"] = """Fetch the latest US Treasury yields (3M, 2Y, 5Y, 10Y, 30Y) and the 10Y−2Y and 10Y−3M spread series.
Use when: you need current government bond yields, a risk-free rate, or the shape of the curve.
Logic: Pulls the last 30 days of FRED TB3MS, DGS2, DGS5, DGS10, DGS30, T10Y2Y, T10Y3M and keeps the latest non-missing value of each.
Inputs: none. Needs FRED_API_KEY.
Returns: yields {series: value %, date, title}, fetched_date.
Related: bond_yield_spread, macro_fred_series, valuation_capm_cost_of_equity.
Source: fin-research-agent."""

# ── valuation ─────────────────────────────────────────────────────────────────
D["valuation_capm_cost_of_equity"] = """Compute cost of equity with CAPM: risk-free rate + beta × equity risk premium.
Use when: setting the discount rate for equity or the equity part of WACC.
Logic: Ke = Rf + β × ERP.
Inputs: risk_free_rate, equity_risk_premium as decimals; beta. Get the ERP from valuation_fetch_equity_risk_premium and the risk-free rate from macro_fred_series('DGS10').
Returns: cost_of_equity (decimal).
Related: valuation_wacc, valuation_fetch_equity_risk_premium, quant_beta.
Source: pipeline logic (standalone)."""

D["valuation_wacc"] = """Compute the weighted average cost of capital (WACC) from market-value weights.
Use when: discounting company cash flows (DCF) or setting a hurdle rate. Not meaningful for banks or insurers.
Logic: We = MktCap/(MktCap + Debt), Wd = Debt/(MktCap + Debt); WACC = We·Ke + Wd·Kd·(1 − t); t falls back to 21% if outside (0, 50%].
Inputs: market_cap, total_debt (same unit); cost_of_equity and pre_tax_cost_of_debt as decimals; tax_rate (default 21%; values outside 0–50% fall back to 21%).
Returns: wacc, weight_equity, weight_debt, after_tax_cost_of_debt, tax_rate.
Related: valuation_capm_cost_of_equity, bond_rating_implied_cost_of_debt, credit_is_derived_cost_of_debt.
Source: pipeline logic (standalone)."""

D["valuation_multiples"] = """Compute market cap, enterprise value and valuation multiples: P/E, P/B, P/TBV, EV/EBITDA, EV/Sales.
Use when: valuing a company relative to its earnings, book value or sales, or comparing with peers.
Logic: MktCap = price × diluted shares; EV = MktCap + debt + minority + preferred − cash; EPS = NI/shares; P/E, P/B, P/TBV = MktCap ÷ NI / book / tangible book; EV/EBITDA, EV/Sales = EV ÷ EBITDA / revenue. A multiple is None when its denominator ≤ 0.
Inputs: share price, diluted shares; optional net income, book equity, tangible book, total debt, cash, minority interest, preferred, EBITDA, revenue (same currency unit).
Returns: market_cap, enterprise_value (mkt cap + debt + minority + preferred − cash), eps, pe, pb, p_tbv, ev_ebitda, ev_sales (None when the denominator is ≤ 0).
Related: valuation_peer_percentile, valuation_fetch_peer_comparison.
Source: pipeline logic (standalone)."""

D["valuation_peer_percentile"] = """Rank one company's metric within a peer group: percentile, peer median and gap to median.
Use when: you have a metric for the company and its peers and want to know where it stands.
Logic: Percentile = share of peers below the subject × 100 (flipped to 100 − x when lower is better); peer median from the sorted list; vs_median = subject − median.
Inputs: subject_value, peer_values (list); higher_is_better (true for ROE, false for P/E-style metrics where cheaper is better).
Returns: percentile (0–100), peer_median, n_peers, vs_median.
Related: valuation_fetch_peer_comparison, valuation_multiples.
Source: pipeline logic (standalone)."""

D["valuation_fetch_equity_risk_premium"] = """Fetch the current implied US equity risk premium published by Damodaran (NYU Stern).
Use when: you need an ERP for CAPM / cost of equity.
Logic: Downloads Damodaran's ERPbymonth.xlsx ('Last 12 months data', fallback 'Historical ERP'); uses a local cache if < 3 months old; falls back to cache, then a hard-coded value, if offline.
Inputs: none. Downloads and caches Damodaran's monthly file; falls back to a recent hard-coded value if offline (as_of says so).
Returns: equity_risk_premium (decimal), as_of.
Related: valuation_capm_cost_of_equity, valuation_wacc.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["valuation_fetch_peer_comparison"] = """Fetch a company's industry peers and compare valuation and quality: P/E, EV/EBITDA, P/B, ROE, revenue growth.
Use when: you need a peer table or relative-valuation context without supplying peers yourself.
Logic: Peers = yfinance Industry(industryKey).top_companies (peers.csv fallback); P/E, EV/EBITDA, P/B, ROE, revenue growth from yfinance .info for subject and peers; peer median and percentile per metric (inverted for multiples so cheaper = higher); same-day SQLite cache.
Inputs: ticker (peers auto-derived from Yahoo Finance industry data).
Returns: peer list with metrics, peer medians and the company's percentile rank on each metric.
Related: valuation_peer_percentile, valuation_multiples.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["valuation_fetch_analyst_targets"] = """Fetch sell-side analyst price targets versus the current share price.
Use when: you want consensus target prices or the implied upside / downside.
Logic: yfinance Ticker.analyst_price_targets snapshot; upside_pct = (mean target − current)/current.
Inputs: ticker.
Returns: current, low, median, mean, high (price targets), upside_pct (to mean, decimal), fetched_date.
Related: valuation_fetch_estimate_revisions.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["valuation_fetch_estimate_revisions"] = """Fetch how consensus EPS and revenue estimates have changed over the last 30, 60 and 90 days.
Use when: checking whether analysts are revising forecasts up or down (earnings momentum).
Logic: yfinance eps_trend (current vs 7/30/60/90 days ago) and revenue_estimate for current quarter, current year, next year; trend Rising / Falling if EPS moved > ±1% vs 90 days ago, else Stable.
Inputs: ticker.
Returns: per period (current / next quarter, current / next year): EPS and revenue consensus now vs 30 / 60 / 90 days ago, trend (Rising / Falling / Stable), pct_change.
Related: valuation_fetch_analyst_targets.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

# ── equity ────────────────────────────────────────────────────────────────────
D["equity_margins"] = """Compute profitability margins: gross, operating, EBITDA, net and free-cash-flow margin.
Use when: analysing how much of each sale becomes profit or cash.
Logic: Each margin = line item / revenue. Gross margin is dropped (with a note) if it equals operating margin (not reported separately) or exceeds 100%.
Inputs: revenue; optional gross profit, operating income, EBITDA, net income, free cash flow (same unit).
Returns: gross_margin, operating_margin, ebitda_margin, net_margin, fcf_margin (decimals), note. Gross margin is None when it equals operating margin (not reported separately) or exceeds 100% (data error).
Related: equity_returns, equity_growth, credit_red_flags.
Source: pipeline logic (standalone)."""

D["equity_returns"] = """Compute return on equity (ROE), return on assets (ROA) and a return on invested capital (ROIC) proxy.
Use when: judging how efficiently a company turns capital into profit.
Logic: ROE = NI / average equity (equity only if no prior; None if ≤ 0); ROA = NI / total assets; ROIC proxy = OI × (1 − t) / (equity + debt), or / total assets when equity ≤ 0 or no debt.
Inputs: net income, total assets, equity; optional prior-year equity (ROE then uses average equity), operating income and total debt (for ROIC), tax_rate (default 21%).
Returns: roe (None if equity ≤ 0), roa, roic_proxy (operating income × (1 − tax) / (equity + debt), or / total assets when equity ≤ 0).
Related: equity_margins, equity_efficiency.
Source: pipeline logic (standalone)."""

D["equity_growth"] = """Compute year-on-year growth and the compound annual growth rate (CAGR) of any metric over several years.
Use when: measuring growth in revenue, earnings, dividends or any series.
Logic: YoY % = (cur − prev)/|prev| × 100, skipped if prev is 0 / missing or the sign flips; CAGR = (newest / oldest)^(1/(n−1)) − 1 over valid values, needs ≥ 3 and both ends > 0.
Inputs: values ordered newest first, e.g. [FY25, FY24, FY23]. YoY is skipped across a sign change or from zero; CAGR needs ≥ 3 values and a positive start and end.
Returns: yoy_pct (list, newest first), cagr (decimal), n_years.
Related: equity_operating_leverage, equity_dividend_analysis.
Source: pipeline logic (standalone)."""

D["equity_operating_leverage"] = """Compute the degree of operating leverage: % change in operating income per 1% change in revenue.
Use when: assessing how sensitive profits are to sales, or explaining a profit swing.
Logic: DOL = (%Δ operating income, on |prior OI|) ÷ (%Δ revenue); non_representative = |DOL| > threshold.
Inputs: revenue and operating income for this year and the prior year; distortion_threshold (default 15x).
Returns: operating_leverage, non_representative (true when |ratio| > threshold — the margin swung on a low base).
Related: equity_growth, equity_margins, credit_red_flags.
Source: pipeline logic (standalone)."""

D["equity_efficiency"] = """Compute asset and inventory efficiency: asset turnover, inventory turnover and days sales of inventory (DSI).
Use when: checking how hard assets work or how long stock sits before it sells.
Logic: Asset turnover = revenue / total assets; inventory turnover = COGS / inventory; DSI = inventory / COGS × 365 (only when both > 0).
Inputs: revenue, total assets; optional COGS and inventory (same unit).
Returns: asset_turnover, inventory_turnover, dsi_days (inventory metrics are None when inventory ≤ 0 or COGS ≤ 0).
Related: equity_returns, equity_margins.
Source: pipeline logic (standalone)."""

D["equity_free_cash_flow"] = """Compute free cash flow (operating cash flow − capex) and FCF yield.
Use when: measuring the cash a company generates after investment, or valuing it on cash flow.
Logic: FCF = OCF − |capex|; FCF ex-acquisitions = FCF − |acquisitions|; FCF yield = FCF / market cap; FCF/EV = FCF / EV.
Inputs: operating cash flow, capital expenditures (sign ignored); optional acquisitions, market cap, enterprise value.
Returns: free_cash_flow, fcf_ex_acquisitions, fcf_yield (FCF / market cap), fcf_to_ev.
Related: equity_margins, equity_dividend_analysis, valuation_multiples.
Source: pipeline logic (standalone)."""

D["equity_dividend_analysis"] = """Analyse a dividend record: dividend per share, growth streak, CAGR, payout ratios, coverage and a 0–100 safety score.
Use when: judging whether a dividend is sustainable and growing.
Logic: Per year: DPS = dividends / shares; payout = dividends / base and / NI; coverage = base / dividends. Streak = consecutive YoY DPS rises from newest; CAGR over all years. Score starts at 50: +20 payout < 50%, +10 < 75%, −10 > 90%, −20 > 100%; +15 streak ≥ 5, +10 ≥ 3; +10 CAGR > 5%, +5 > 3%; −10 latest cut; −20 no dividends; clamped 0–100.
Inputs: lists ordered newest first, same length: dividends paid, diluted shares, net income, payout base (FCF by default; AFFO for REITs; net income for banks); payout_base_label to name the base.
Returns: dps, dps_yoy_pct, consecutive_growth_years, dps_cagr_pct, payout ratios (%), dividend_coverage, dividend_safety_score (higher = safer).
Related: equity_free_cash_flow, equity_growth.
Source: pipeline logic (standalone)."""

D["equity_fetch_company_overview"] = """Fetch a company's business description and a breakdown of revenue by segment.
Use when: you need to know what a company does and where its revenue comes from.
Logic: Business summary from yfinance .info longBusinessSummary; segment revenue from the latest 10-K's dimensional XBRL via edgartools (experimental, best effort).
Inputs: ticker.
Returns: summary (business description from Yahoo Finance), segments and period (best-effort from SEC XBRL; may be missing).
Related: pipeline_equity_snapshot.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["equity_fetch_insider_transactions"] = """Fetch open-market insider buying and selling (SEC Form 4) for a US company.
Use when: checking whether directors and officers are buying or selling their own shares.
Logic: Parses SEC Form 4 filings in the lookback window with edgartools; counts open-market buys / sells only (option exercises, RSU vesting, gifts ignored); net value = buys − sells; cluster buying = ≥ 3 distinct non-10b5-1 buyers. Cached in SQLite.
Inputs: ticker; lookback_days (default 90).
Returns: buy_count, sell_count, buy_value, sell_value, net_value, cluster_buying (≥ 3 insiders bought), transactions [{date, insider_name, position, transaction BUY/SELL, shares, price, value}].
Related: equity_fetch_institutional_ownership, equity_fetch_short_interest.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["equity_fetch_institutional_ownership"] = """Fetch the largest institutional shareholders (13-F holders) and how holdings changed.
Use when: checking who owns the stock and whether big funds are adding or trimming.
Logic: yfinance snapshot of the top-10 institutional holders, % institutional and % insider; stored per run in SQLite so 1-year and 3-year changes in shares and % can be computed once history exists.
Inputs: ticker.
Returns: top holders with shares and % held, plus changes versus snapshots stored on earlier calls.
Related: equity_fetch_insider_transactions, equity_fetch_short_interest.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["equity_fetch_short_interest"] = """Fetch current short interest for a stock: shares sold short, % of float and days to cover.
Use when: gauging bearish positioning or squeeze risk.
Logic: yfinance .info FINRA fields: sharesShort, shortPercentOfFloat, shortRatio (= days to cover); history kept in SQLite.
Inputs: ticker.
Returns: the current short-interest snapshot (stored locally on each call to build a history).
Related: equity_fetch_institutional_ownership, technical_fetch_price_context.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

# ── earnings quality ──────────────────────────────────────────────────────────
D["earnings_quality_sbc"] = """Measure share-based compensation (SBC) as a share of revenue and gross profit over 3 years.
Use when: checking how much employee stock pay dilutes shareholders or flatters cash flow (common in tech).
Logic: SEC XBRL ShareBasedCompensation, Revenues (or RevenueFromContractWithCustomer…) and GrossProfit from the last 3 10-Ks, matched by fiscal year; SBC % of revenue and of gross profit; flag on the latest year: > 15% red, > 8% watch, else clean.
Inputs: ticker (US SEC filer).
Returns: yearly SBC, % of revenue, % of gross profit, trend, flag (clean / watch > 8% / red flag > 15% of revenue).
Related: earnings_quality_gaap_vs_nongaap, earnings_quality_accruals.
Source: fin-research-agent."""

D["earnings_quality_gaap_vs_nongaap"] = """Fetch 3 years of the GAAP lines companies usually add back in non-GAAP earnings.
Use when: estimating how far 'adjusted' earnings sit above GAAP earnings.
Logic: Pulls the usual add-back lines from SEC XBRL for the last 3 annual periods: NetIncomeLoss, OperatingIncomeLoss, ShareBasedCompensation, R&D, RestructuringCharges, DepreciationDepletionAndAmortization. No adjustment is computed.
Inputs: ticker (US SEC filer).
Returns: net income, operating income, SBC, R&D, restructuring charges, D&A by year (SEC XBRL).
Related: earnings_quality_sbc, earnings_quality_accruals.
Source: fin-research-agent."""

D["earnings_quality_accruals"] = """Measure earnings quality: the accruals ratio and how much profit turns into cash.
Use when: testing whether reported profit is backed by cash (high accruals = lower quality).
Logic: From SEC XBRL per fiscal year: accruals ratio = (NI − OCF) / total assets × 100; FCF = OCF − |capex|; cash conversion = FCF / NI; flag: > 5% red, > 2% watch.
Inputs: ticker (US SEC filer).
Returns: accruals_by_year [{fiscal_year, net_income, operating_cash_flow, free_cash_flow, accruals_ratio_pct, fcf_to_net_income, flag}].
Related: earnings_quality_gaap_vs_nongaap, equity_free_cash_flow.
Source: fin-research-agent."""

D["earnings_quality_deferred_revenue"] = """Fetch the trend in deferred revenue (cash collected before it is earned).
Use when: analysing subscription / SaaS companies, where growing deferred revenue signals future sales.
Logic: SEC XBRL DeferredRevenueCurrent and Revenues for the last 4 years, matched by year; deferred revenue % of revenue.
Inputs: ticker (US SEC filer).
Returns: deferred_revenue_trend [{fiscal_year, deferred_revenue, total_revenue, deferred_as_pct_revenue}].
Related: earnings_quality_accruals, equity_growth.
Source: fin-research-agent."""

D["earnings_quality_goodwill"] = """Measure goodwill as a share of total assets, an indicator of write-down (impairment) risk.
Use when: a company has grown by acquisition and you want to know how much of its asset base is goodwill.
Logic: SEC XBRL Goodwill, IntangibleAssetsNetExcludingGoodwill and Assets per year; goodwill % of assets and (goodwill + intangibles) % of assets; flag: goodwill > 50% red, > 30% watch.
Inputs: ticker (US SEC filer).
Returns: goodwill_analysis [{fiscal_year, goodwill, intangibles_excl_goodwill, total_assets, goodwill_pct_assets, total_intangibles_pct_assets, flag}].
Related: valuation_multiples (P/TBV), credit_altman_z_score.
Source: fin-research-agent."""

# ── technical ─────────────────────────────────────────────────────────────────
D["technical_rsi"] = """Compute the Relative Strength Index (RSI), a 0–100 momentum oscillator.
Use when: checking whether a stock looks overbought (> 70) or oversold (< 30).
Logic: Daily changes split into gains and losses; avg gain and avg loss = simple mean of the last `period` changes; RSI = 100 − 100/(1 + avg gain/avg loss); 100 if no losses. None if fewer than period + 1 prices.
Inputs: closing prices ordered oldest first; period (default 14). Uses simple averages of gains / losses, not Wilder smoothing.
Returns: rsi, period.
Related: technical_macd, technical_bollinger_bands.
Source: fin-research-agent."""

D["technical_sma"] = """Compute a simple moving average of the most recent prices.
Use when: identifying trend direction or support / resistance (e.g. 50- or 200-day average).
Logic: Mean of the last `period` prices; None if too few.
Inputs: prices ordered oldest first; period.
Returns: sma, period.
Related: technical_ema, technical_fetch_price_context.
Source: fin-research-agent."""

D["technical_ema"] = """Compute an exponential moving average, which weights recent prices more heavily.
Use when: you want a trend line that reacts faster than a simple moving average.
Logic: Seed with the SMA of the first `period` prices, then EMA = (price − EMA) × 2/(period + 1) + EMA through the rest.
Inputs: prices ordered oldest first; period.
Returns: ema, period.
Related: technical_sma, technical_macd.
Source: fin-research-agent."""

D["technical_macd"] = """Compute MACD (moving average convergence divergence): MACD line, signal line, histogram and crossover.
Use when: spotting trend changes and momentum shifts.
Logic: MACD line = EMA(fast) − EMA(slow); signal = EMA(signal) of the MACD line; histogram = MACD − signal; crossover Bullish if MACD > signal; momentum Strengthening if histogram > 0.
Inputs: closing prices ordered oldest first; fast (12), slow (26), signal (9) periods. Needs ≥ slow + signal prices.
Returns: macd_line, signal_line, histogram, crossover (Bullish / Bearish), momentum (Strengthening / Weakening).
Related: technical_rsi, technical_ema.
Source: fin-research-agent."""

D["technical_bollinger_bands"] = """Compute Bollinger Bands: a moving average with bands two standard deviations above and below.
Use when: judging whether price is stretched relative to recent volatility, or volatility is contracting.
Logic: Middle = SMA(period); σ = population std dev of the same window; upper / lower = middle ± num_std·σ; bandwidth = (upper − lower)/middle × 100; %B = (price − lower)/(upper − lower); position vs bands.
Inputs: prices ordered oldest first; period (20); num_std (2).
Returns: upper_band, middle_band, lower_band, current_price, bandwidth_pct, percent_b (0 = lower band, 1 = upper band), position.
Related: technical_atr, quant_historical_volatility.
Source: fin-research-agent."""

D["technical_atr"] = """Compute the Average True Range (ATR), the average daily trading range — a volatility measure in price terms.
Use when: setting stop-loss distances or position sizes, or comparing day-to-day volatility.
Logic: True range = max(high − low, |high − prev close|, |low − prev close|); ATR = simple mean of the last `period` true ranges.
Inputs: highs, lows and closes, ordered oldest first, same length; period (14).
Returns: atr (in price units), period.
Related: technical_bollinger_bands, quant_historical_volatility.
Source: fin-research-agent."""

D["technical_fetch_price_context"] = """Fetch a stock's recent price context: 52-week range and position, 30 / 90 / 200-day moving averages and volume.
Use when: you need a quick read of where the price sits versus its range and trend, without supplying prices.
Logic: yfinance 1-year daily history: 52-week high / low and position = (price − low)/(high − low); SMA 30 / 90 / 200 and % distance; last volume vs 90-day average.
Inputs: ticker (Yahoo Finance symbol).
Returns: current price, 52-week high / low and position, SMA 30 / 90 / 200 vs price, volume vs 90-day average.
Related: technical_fetch_momentum, technical_sma.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["technical_fetch_momentum"] = """Fetch total returns over 1m, 3m, 6m, 12m, 3y and 5y versus the S&P 500 (SPY), the sector ETF and industry peers.
Use when: checking relative performance — is the stock beating its market, sector and peers?
Logic: yfinance 5-year daily closes; return = close[-1]/close[-N] − 1 for N = 21, 63, 126, 252, 756, 1260 trading days; compared with SPY and the sector SPDR ETF; peer rank = percentile vs yfinance industry top companies.
Inputs: ticker; sector (e.g. 'Technology', 'Energy', 'Financials'; 'General' skips the sector ETF).
Returns: returns by horizon for the stock, SPY, sector ETF and peers, and the stock's percentile rank among peers.
Related: technical_fetch_price_context, valuation_fetch_peer_comparison.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

# ── quant ─────────────────────────────────────────────────────────────────────
D["quant_historical_volatility"] = """Compute realised (historical) volatility from daily prices.
Use when: measuring how much a price moves, for risk sizing or comparing assets.
Logic: Log returns ln(Pt/Pt−1); sample std dev (n − 1); × √252 when annualised.
Inputs: daily prices ordered oldest first; annualize (default true, × √252).
Returns: volatility (decimal, e.g. 0.25 = 25% a year), annualized.
Related: quant_value_at_risk, quant_max_drawdown, technical_atr.
Source: fin-research-agent."""

D["quant_max_drawdown"] = """Compute the largest peak-to-trough fall in a price series.
Use when: describing worst-case historical loss for a stock, fund or portfolio.
Logic: Running peak; drawdown = (price − peak)/peak; reports the most negative value × 100 with peak and trough indices.
Inputs: prices ordered oldest first.
Returns: max_drawdown_pct (negative, e.g. −30.5), peak_index, trough_index.
Related: quant_historical_volatility, quant_value_at_risk.
Source: fin-research-agent."""

D["quant_value_at_risk"] = """Compute historical Value at Risk (VaR): the loss threshold not exceeded at a given confidence.
Use when: estimating a bad-day loss for a position or portfolio.
Logic: Historical method: sort returns, VaR = return at index int((1 − confidence) × n). None if < 20 returns.
Inputs: periodic returns as decimals (≥ 20 observations), oldest first; confidence (default 0.95).
Returns: var (a return, e.g. −0.025 = 2.5% loss), confidence.
Related: quant_historical_volatility, quant_skewness_kurtosis.
Source: fin-research-agent."""

D["quant_beta"] = """Compute a stock's beta against a benchmark, with annualised alpha and R².
Use when: you need market sensitivity for CAPM, or to compare how risky a stock is versus the index.
Logic: OLS of asset on benchmark: β = cov/var(benchmark) (sample); α = mean(asset) − β·mean(bench), annualised × 252; R² = 1 − SSres/SStot; standard error of β.
Inputs: asset_returns and benchmark_returns as decimals, same length (≥ 30), oldest first.
Returns: beta, alpha_annualized, r_squared, standard_error, n_observations, interpretation.
Related: valuation_capm_cost_of_equity, quant_correlation, quant_linear_regression.
Source: fin-research-agent."""

D["quant_correlation"] = """Compute the Pearson correlation between two series.
Use when: checking diversification between assets, or how closely a stock tracks a factor (e.g. oil price).
Logic: Pearson r = sample cov / (σa·σb); R² = r²; label: > 0.7 strong, > 0.3 moderate, > −0.3 weak, > −0.7 moderate negative, else strong negative.
Inputs: two series of equal length (≥ 10), ideally returns, oldest first.
Returns: correlation (−1 to 1), r_squared, n_observations, interpretation.
Related: quant_beta, quant_linear_regression.
Source: fin-research-agent."""

D["quant_skewness_kurtosis"] = """Compute the skewness and excess kurtosis of a return distribution.
Use when: checking tail risk — whether big losses or extreme moves happen more often than a normal distribution implies.
Logic: Population moments: skew = mean(z³), excess kurtosis = mean(z⁴) − 3; normal if |skew| < 0.5 and |kurt| < 1, moderate if < 1 and < 3, else highly non-normal.
Inputs: returns as decimals (≥ 20).
Returns: skewness, excess_kurtosis, n_observations, normality_flag.
Related: quant_value_at_risk, quant_historical_volatility.
Source: fin-research-agent."""

D["quant_linear_regression"] = """Fit an ordinary least squares line y = a + b·x and test whether the slope is significant.
Use when: estimating the relationship between two variables (e.g. stock returns vs oil, sales vs GDP).
Logic: OLS: b = Sxy/Sxx, a = ȳ − b·x̄; R²; SE(b) = √(SSres/(n−2)/Sxx); t = b/SE; significance banded by |t| (> 3 p < 0.01, > 2 p < 0.05, > 1.65 p < 0.10).
Inputs: x and y series of equal length (≥ 10); optional labels.
Returns: alpha_intercept, beta_slope, r_squared, t_statistic, p_value_approx, standard_error_beta, interpretation.
Related: quant_beta, quant_correlation.
Source: fin-research-agent."""

D["quant_z_score"] = """Compute how many standard deviations the current value sits from its historical average.
Use when: judging whether a reading (valuation multiple, spread, indicator) is unusually high or low versus history.
Logic: z = (current − mean)/population std dev of history; percentile band by |z|: > 3 extreme, > 2 very elevated, > 1.5 elevated, > 1 above / below average, else near average.
Inputs: current_value; historical_values (≥ 10).
Returns: z_score, historical_mean, historical_std, percentile_label, interpretation.
Related: valuation_peer_percentile, macro_fred_series.
Source: fin-research-agent."""

# ── macro ─────────────────────────────────────────────────────────────────────
D["macro_fred_series"] = """Fetch any US economic or market time series from FRED (Federal Reserve Economic Data).
Use when: you need a specific macro series — inflation (CPIAUCSL), unemployment (UNRATE), 10Y yield (DGS10), Fed funds (FEDFUNDS), GDP (GDPC1), etc.
Logic: FRED API: series metadata (title, units, frequency) + observations between the dates; missing ('.') values skipped.
Inputs: series_id; optional observation_start / observation_end as 'YYYY-MM-DD'. Needs FRED_API_KEY.
Returns: title, units, frequency, observations [{date, value}], summary stats.
Related: macro_recession_indicators, bond_yield_curve_snapshot.
Source: fin-research-agent."""

D["macro_recession_indicators"] = """Fetch a US recession dashboard from FRED in one call.
Use when: assessing where the US business cycle stands or recession risk.
Logic: Latest FRED values of T10Y3M, SAHM, UNRATE, PAYEMS, INDPRO, NFCI, STLFSI4, each with a description; a failed series returns its own error.
Inputs: none. Needs FRED_API_KEY.
Returns: latest values of the 10Y−3M spread, Sahm rule, unemployment, payrolls, industrial production and financial-stress / conditions indices.
Related: bond_yield_spread, macro_fred_series, macro_oecd_leading_indicators.
Source: fin-research-agent."""

D["macro_imf_weo_indicator"] = """Fetch an IMF World Economic Outlook indicator, including IMF forecasts, for several countries.
Use when: comparing growth, inflation, unemployment or current accounts across countries, with forward projections.
Logic: IMF DataMapper API /{indicator}; for each requested country sorts the years newest first and reports the latest value and the next-year IMF projection.
Inputs: indicator_code ('NGDP_RPCH' real GDP growth, 'PCPIPCH' inflation, 'LUR' unemployment, 'BCA_NGDPD' current account % GDP); countries as ISO-3 codes (e.g. ['MYS', 'SGP']; default 10 major economies). No key needed.
Returns: values by country and year (actuals and projections).
Related: macro_worldbank_data, macro_oecd_economic_outlook.
Source: fin-research-agent."""

D["macro_worldbank_data"] = """Fetch annual World Bank indicators for one or more countries.
Use when: you need long-run country data — GDP growth, inflation, unemployment, current account, government debt, trade — e.g. for country risk.
Logic: World Bank API v2, one request per indicator for all countries (';'-joined), most recent N annual values each.
Inputs: countries as 2-letter ISO codes (e.g. ['MY', 'SG']; default 10 major economies); indicators as World Bank codes (e.g. 'NY.GDP.MKTP.KD.ZG'; default 6 core macro indicators); most_recent_values (years, default 5). No key needed.
Returns: values by indicator, country and year.
Related: macro_imf_weo_indicator.
Source: fin-research-agent."""

D["macro_oecd_leading_indicators"] = """Fetch OECD Composite Leading Indicators (CLI), which signal turning points in the economy about 6–9 months ahead.
Use when: anticipating expansions or slowdowns across major economies.
Logic: OECD SDMX DF_CLI dataflow (monthly, amplitude-adjusted, 100 = long-term trend) as CSV; per country: latest CLI, value 6 months earlier, trend = expanding if latest > 6 months ago else contracting.
Inputs: countries as ISO-3 codes (default 20 major economies incl. CHN, IND); months_back (24). No key needed.
Returns: per country latest_period, latest_cli, trend; signal_summary (expanding vs contracting countries); interpretation.
Related: macro_oecd_economic_outlook, macro_recession_indicators.
Source: fin-research-agent."""

D["macro_oecd_economic_outlook"] = """Fetch OECD Economic Outlook GDP growth projections.
Use when: you need the OECD's growth forecasts for major economies.
Logic: OECD SDMX national-accounts dataflow DF_NAAG_I (annual real GDP growth, B1GQ_R_GR) as CSV from (this year − years_back); per country, newest year first.
Inputs: countries as ISO-3 codes (default 10 OECD economies); years_back (2). No key needed.
Returns: GDP growth projections by country and year.
Related: macro_imf_weo_indicator, macro_oecd_leading_indicators.
Source: fin-research-agent."""

D["macro_ecb_policy_rates"] = """Fetch European Central Bank policy rates: deposit facility rate and main refinancing rate.
Use when: you need euro-area interest-rate policy or its recent path.
Logic: ECB SDMX FM dataflow, monthly: deposit facility rate (KR.DFR.LEV) and main refinancing rate (KR.MRR_RT.LEV); latest value and history.
Inputs: months_back (default 24). No key needed.
Returns: deposit_facility_rate, main_refinancing_rate (recent observations), interpretation.
Related: macro_ecb_inflation, macro_ecb_m3_money_supply.
Source: fin-research-agent."""

D["macro_ecb_inflation"] = """Fetch euro-area HICP inflation, headline and core (excluding food and energy).
Use when: analysing euro-area inflation versus the ECB's 2% target.
Logic: ECB SDMX ICP dataflow, annual rate of change: headline HICP (ICP/M.U2.N.000000.4.ANR) and core excl. food & energy (ICP/M.U2.N.XEF000.4.ANR).
Inputs: months_back (default 24). No key needed.
Returns: headline_hicp, core_hicp (recent observations), interpretation.
Related: macro_ecb_policy_rates.
Source: fin-research-agent."""

D["macro_ecb_m3_money_supply"] = """Fetch euro-area M3 money supply annual growth.
Use when: gauging euro-area monetary conditions and liquidity.
Logic: ECB SDMX BSI dataflow (BSI/M.U2.Y.V.M30.X.1.U2.2300.Z01.A): M3 annual growth rate, latest and history.
Inputs: months_back (default 24). No key needed.
Returns: recent M3 annual growth observations, interpretation.
Related: macro_ecb_policy_rates, macro_ecb_inflation.
Source: fin-research-agent."""

# ── filings ───────────────────────────────────────────────────────────────────
D["filings_recent"] = """List a US company's recent SEC filings with dates and links.
Use when: finding the latest 10-K, 10-Q or 8-K, or a 10-K filing date for credit_fetch_debt_schedule.
Logic: Ticker → CIK via sec.gov company_tickers.json; reads the data.sec.gov submissions feed, filters by form type with a per-form cap, and builds the primary-document and EDGAR viewer links.
Inputs: ticker; optional form_types filter, e.g. ['10-K', '8-K']. Set SEC_IDENTITY ('Name email').
Returns: filings [{form, date, accession_number, url}].
Related: filings_specific_fact, credit_fetch_debt_schedule.
Source: fin-research-agent."""

D["filings_specific_fact"] = """Fetch the reported history of one financial line item from SEC XBRL data (annual and quarterly).
Use when: you need a specific reported figure over time — e.g. 'Revenues', 'NetIncomeLoss', 'LongTermDebt', 'CashAndCashEquivalentsAtCarryingValue'.
Logic: Ticker → CIK; data.sec.gov companyconcept/{taxonomy}/{concept}; returns every reported value with period end, form and filing date.
Inputs: ticker; concept (XBRL tag name); taxonomy (default 'us-gaap'; 'ifrs-full' for IFRS filers). Set SEC_IDENTITY.
Returns: values [{end_date, value, form (10-K / 10-Q), filed}], newest first, up to 16 periods.
Related: filings_recent, pipeline_equity_snapshot.
Source: fin-research-agent."""

# ── pipeline ──────────────────────────────────────────────────────────────────
D["pipeline_equity_snapshot"] = """Run the full equity analysis for a US-listed company and return all results as data (no PDF).
Use when: you want a complete picture in one call — 5 years of fundamentals, risk and solvency (Altman Z, WACC, debt maturity), valuation, red flags, trend commentary, management guidance and track record.
Logic: EquityAnalystOrchestrator.run_data_only: loads up to 5 years of SEC XBRL financials, then runs the Fundamental, Risk, Valuation, Trend-commentary and Guidance agents (the same formulas as the credit_ / equity_ / valuation_ tools) and returns their outputs.
Inputs: ticker; optional sector (auto-detected from the SEC industry code when omitted). Slow: tens of seconds.
Returns: ticker, sector, market_cap, periods, fundamental, risk, valuation, commentary, guidance, track_analysis, execution_quality, communication_quality, management_quality.
Related: pipeline_pdf_brief; individual credit_ / equity_ / valuation_ tools for single metrics.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""

D["pipeline_pdf_brief"] = """Generate the multi-page PDF equity research brief for a US-listed company.
Use when: the user wants a finished, shareable report rather than raw numbers.
Logic: EquityAnalystOrchestrator.run: the same steps as pipeline_equity_snapshot, then renders the multi-page PDF with ReportLab into output_dir.
Inputs: ticker; optional sector, author (printed on the report), output_dir (default ~/EquityReports). Slow.
Returns: pdf_path.
Related: pipeline_equity_snapshot.
Source: pipeline (needs EQUITY_PIPELINE_PATH)."""


def apply() -> None:
    """Replace each tool's docstring in the source files with its description above."""
    import ast
    import pathlib

    src = pathlib.Path(__file__).resolve().parent.parent / "src" / "financial_toolbox"
    done = set()
    for path in src.glob("*.py"):
        text = path.read_text()
        tree = ast.parse(text)
        lines = text.splitlines(keepends=True)
        edits = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in D:
                doc = node.body[0]
                indent = " " * doc.col_offset
                body = D[node.name].replace("\n", "\n" + indent)
                edits.append((doc.lineno, doc.end_lineno, f'{indent}"""{body}"""\n'))
                done.add(node.name)
        for start, end, new in sorted(edits, reverse=True):
            lines[start - 1:end] = [new]
        path.write_text("".join(lines))
    missing = set(D) - done
    if missing:
        raise SystemExit(f"descriptions without a matching tool: {sorted(missing)}")
    print(f"updated {len(done)} tool descriptions")


if __name__ == "__main__":
    apply()
