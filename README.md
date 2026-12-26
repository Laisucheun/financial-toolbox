# financial-toolbox

An MCP (Model Context Protocol) server that turns the analysis functions from the
**[Equity Snapshot Pipeline](https://github.com/Laisucheun/Equity_Snapshot_Pipeline)** and the
financial-analysis tools from **[fin-research-agent](https://github.com/Schadenfreunde/fin-research-agent)**
into **70 reusable tools** (one version of each function), grouped by domain: credit, bond, valuation, equity, earnings quality,
technical, quant, macro, SEC filings and full pipeline runs.

Any MCP client (Claude Desktop, Claude Code, other agents) can call them.

## How the tools are built

| Kind | What it means | Needs |
|---|---|---|
| **Pipeline logic (standalone)** | Pure calculator re-implementing the Equity Snapshot Pipeline's formulas and guards (Altman Z, WACC, ROIC proxy, CAGR rules, red-flag thresholds, debt-maturity WAM, dividend safety score). Takes numbers, returns numbers. | Nothing |
| **Credit-evaluation-pack logic (standalone)** | Pure calculator re-implementing the lending rules from the author's credit evaluation pack: DSCR (Debt Service Coverage Ratio), cash conversion cycle and the 7-factor credit scorecard with its 1–7 rating. Scorecard cut-offs are illustrative, not calibrated on default data. | Nothing |
| **Pipeline** | Thin wrapper that imports your local pipeline clone and calls its loaders / orchestrator. | `EQUITY_PIPELINE_PATH` + the pipeline's dependencies |
| **fin-research-agent** | Vendored code (MIT) from fin-research-agent's `tools/` folder, imports rewired, logic unchanged. | FRED tools need `FRED_API_KEY`; others are free |

Every tool returns JSON and **never raises**: any exception, invalid input or empty result comes back as
`{"error": "...", "tool": "<tool name>"}`.

**Conventions**
- Ratios and rates are **decimals** (0.052 = 5.2%) unless the field ends in `_pct`.
- `equity_` series inputs are **newest first** (FY25, FY24, …), like the pipeline.
- `technical_` and `quant_` price / return series are **oldest first** (chronological).

## Setup

```bash
git clone <this repo> financial-toolbox && cd financial-toolbox
pip install -e .                 # calculators, macro, SEC filings
pip install -e ".[pipeline]"     # also needed for the pipeline_* and *_fetch_* tools
```

Environment variables:

| Variable | Used by | Notes |
|---|---|---|
| `SEC_IDENTITY` | SEC tools | `"Your Name you@email.com"` — SEC asks for a contact in the User-Agent |
| `FRED_API_KEY` | `bond_fetch_all_oas_spreads`, `bond_yield_curve_snapshot`, `macro_fred_series`, `macro_recession_indicators` | Free key from fred.stlouisfed.org |
| `EQUITY_PIPELINE_PATH` | `[pipeline]` tools | Path to a local clone of Equity_Snapshot_Pipeline |

### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "financial-toolbox": {
      "command": "python",
      "args": ["-m", "financial_toolbox"],
      "env": {
        "SEC_IDENTITY": "Your Name you@email.com",
        "FRED_API_KEY": "your-fred-key",
        "EQUITY_PIPELINE_PATH": "C:/path/to/Equity_Snapshot_Pipeline"
      }
    }
  }
}
```

### Claude Code

```bash
claude mcp add financial-toolbox -e SEC_IDENTITY="Your Name you@email.com" -e FRED_API_KEY=... \
  -e EQUITY_PIPELINE_PATH=/path/to/Equity_Snapshot_Pipeline -- python -m financial_toolbox
```

Or run it directly: `financial-toolbox` (stdio).

## Tool descriptions (for LLM tool selection)

Every tool's description — what the MCP client and the LLM see — uses the same structure:

```
<what it does, one sentence>
Use when: <the situation that calls for this tool>
Logic:    <the formula or method, step by step, incl. thresholds and data source>
Inputs:   <units, ordering, where to get each input>
Returns:  <the keys that come back>
Related:  <neighbouring tools, e.g. the fetch tool that feeds this calculator>
Source:   pipeline logic (standalone) / pipeline (needs EQUITY_PIPELINE_PATH) / fin-research-agent
```

The descriptions live in `scripts/descriptions.py`; run `python scripts/descriptions.py` to write them into the
tool docstrings, then `python scripts/gen_catalog.py` to refresh the catalog below. A test fails if any tool
is missing a section or points to a tool that doesn't exist.

## Tool catalog

Each row shows the tool's **inputs**, the **logic** it applies (formula, thresholds or data source and method)
and its **output**. Regenerate this section with `python scripts/gen_catalog.py` after adding tools.

Legend: no mark = pure calculator (works offline, no setup) · 🌐 = fetches live data (network; some need
`FRED_API_KEY` or `SEC_IDENTITY`) · 🔌 = needs the Equity Snapshot Pipeline (`EQUITY_PIPELINE_PATH`) and network.
A function becomes a tool automatically when it lives in a domain module and its name starts with the domain prefix.

<!-- CATALOG:START -->
### Credit & solvency (`credit_`, 12 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `credit_altman_z_score` | Compute the Altman Z-score, a bankruptcy-risk score for a non-financial company, and its zone | working capital, retained earnings, EBIT, market value of equity, total liabilities, revenue, total assets — all in the same currency unit. Not valid for banks, insurers, E&P producers or regulated utilities | Z = 1.2·(WC/TA) + 1.4·(RE/TA) + 3.3·(EBIT/TA) + 0.6·(MVE/TL) + 1.0·(Sales/TA); zone: Z > 2.99 Safe, > 1.81 Grey, else Distress. Errors if TA or TL ≤ 0 | z_score, zone (Safe > 2.99, Grey zone 1.81–2.99, Distress zone < 1.81), the five weighted components. It is a score, not a probability |
| `credit_liquidity_ratios` | Compute short-term liquidity: current ratio, quick ratio, cash ratio and working capital | current assets, current liabilities; optional inventory, cash and short-term investments (same currency unit) | Current = CA/CL; Quick = (CA − Inventory)/CL; Cash = (Cash + ST investments)/CL (only if cash given); Working capital = CA − CL | current_ratio, quick_ratio ((CA − inventory) / CL), cash_ratio ((cash + ST investments) / CL), working_capital |
| `credit_leverage_ratios` | Compute leverage and debt-service ratios: D/E, debt-to-capital, net debt/EBITDA and interest coverage | total debt; optional equity, EBITDA, cash, EBIT, interest expense (sign ignored). Same currency unit | Net debt = Debt − Cash; D/E = Debt/Equity (equity > 0); Debt/Capital = Debt/(Debt + Equity); Net debt/EBITDA (EBITDA > 0); Coverage = EBIT/\|Interest\| | debt_to_equity (None if equity ≤ 0), debt_to_capital, net_debt, net_debt_to_ebitda, interest_coverage (EBIT / interest) |
| `credit_is_derived_cost_of_debt` | Estimate a company's blended cost of debt from its own financials: interest expense / average total debt | annual interest expense, total debt at the start and end of the year (same unit) | Average debt = (Debt_begin + Debt_end)/2; Kd = \|Interest expense\| / Average debt | cost_of_debt (decimal), average_debt |
| `credit_debt_maturity_profile` | Analyse a debt maturity schedule: maturity wall, weighted-average maturity (WAM) and refinancing-risk flags | maturities as {year label: amount}, e.g. {"2027": 500, "2028": 300, "thereafter": 1200}; total debt; the filing year (WAM is measured from it) | Sort buckets by year; % = amount / max(total debt, Σ buckets); WAM = Σ(years from filing × amount)/Σ amount for buckets 1–30 yrs out; flag any year ≥ 25% and the first rolling 3-year window ≥ 45% ('thereafter' excluded) | maturity_wall (amount and % per year), wam_years, maturity_flags (any year ≥ 25% of debt; any 3-year window ≥ 45%) |
| `credit_red_flags` | Screen a company's metrics against red-flag thresholds and explain each breach in plain language | metrics dict with any of current_ratio, de_ratio, de_ratio_prior, interest_coverage, altman_z, gross_margin, gross_margin_prior, revenue_cagr, net_margin (decimals), operating_leverage, ev_ebitda, pe_current, period (e.g. 'FY25'); optional thresholds to override the defaults (current ratio 1.0x, D/E 3.0x, coverage 2.0x, gross-margin drop 500bps, EV/EBITDA 30x, P/E 45x, operating leverage 15x) | Compares each supplied metric with its threshold (defaults merged with overrides): CR < 1.0, D/E > 3.0 or rising vs prior, coverage < 2.0, Altman Z < 1.81 (distress) / ≤ 2.99 (grey), GM drop > 500bps, revenue CAGR < 0, net margin < 0, \|op leverage\| > 15, EV/EBITDA > 30, P/E > 45; writes one sentence per breach | flags (list of sentences with value, threshold and consequence), count, thresholds_used |
| `credit_dscr` | Compute the DSCR (Debt Service Coverage Ratio): how many times a year's cash flow covers interest plus principal due | EBITDA, interest paid, principal due within the year, optional tax paid (signs ignored for costs), optional min_dscr. Same currency unit, same 12-month period | CFADS (cash flow available for debt service) = EBITDA − \|tax paid\|; debt service = \|interest paid\| + \|principal due in the year\|; DSCR = CFADS / debt service; meets_minimum when DSCR ≥ min_dscr (default 1.25x, a common lender floor). Errors if debt service is zero | dscr, cfads, debt_service, min_dscr, meets_minimum, headroom (CFADS − min_dscr × debt service; negative means a shortfall) |
| `credit_cash_conversion_cycle` | Compute the cash conversion cycle: days to collect from customers plus days stock sits, minus days taken to pay suppliers | revenue and cost of sales for the period (cost sign ignored), trade receivables, inventory and trade payables (period-end or average), optional days_in_period (365 for a year, 90 for a quarter) | DSO (days sales outstanding) = receivables / revenue × days; DIO (days inventory outstanding) = inventory / \|cost of sales\| × days; DPO (days payables outstanding) = payables / \|cost of sales\| × days; CCC = DSO + DIO − DPO. Use average balances where available | dso_days, dio_days, dpo_days, ccc_days (None for any part whose denominator is zero) |
| `credit_scorecard` | Grade a borrower on a 7-factor credit scorecard and map it to an internal rating from 1 (Strong) to 7 (High risk) | metrics dict with any of net_debt_to_ebitda, interest_cover, dscr, gearing, current_ratio, ebit_margin (decimal), revenue (in the currency unit, scale cut-offs assume RM or similar); optional net_debt, ebitda, finance_costs, total_equity and altman_z_double_prime for the special cases and overrides | Each factor scores 5 (strong) to 1 (weak) against fixed cut-offs — net debt/EBITDA ≤1.0/2.0/3.0/4.5x (25%), interest cover ≥8/4/2.5/1.5x (20%), DSCR ≥2.0/1.5/1.25/1.0x (20%), gearing ≤0.3/0.6/1.0/2.0x (10%), current ratio ≥2.0/1.5/1.2/1.0x (10%), EBIT margin ≥20/12/7/3% (10%), revenue ≥5bn/1bn/500m/100m (5%). Net cash scores 5; no finance costs scores 5 on cover; negative equity scores 1 on gearing. Missing factors drop out and the rest are re-weighted; over 30% of weight missing marks the grade provisional. Weighted score ≥4.5 → 1, ≥4.0 → 2, ≥3.5 → 3, ≥3.0 → 4, ≥2.5 → 5, ≥2.0 → 6, else 7. Overrides: negative equity → 7; Altman Z'' below 1.10 caps the grade at 5. Cut-offs are illustrative, not calibrated on default data | grade, grade_label, weighted_score, provisional, recommendation, overrides, factors (value, score, weight, note per factor) |
| `credit_fetch_debt_schedule` 🔌 | Fetch a US-listed company's debt data from SEC XBRL: total, current and non-current debt, maturity schedule and interest expense | ticker; filing_date of the 10-K as 'YYYY-MM-DD' (find it with filings_recent) | SEC XBRL companyfacts for the 10-K at filing_date; tag waterfall: debt LongTermDebt → lease obligations → NotesPayable; maturities Y1–Y5 + thereafter; interest InterestExpense → InterestExpenseDebt → InterestPaidNet. Values in USD millions | total_debt_m, current_debt_m, noncurrent_debt_m, maturities {year: millions}, interest_expense_m, source |
| `credit_fetch_debt_note` 🔌 | Parse the debt note of a company's latest 10-K into individual borrowings | ticker (US SEC filer) | edgartools finds the debt note in the latest 10-K by title; regexes for 7 note layouts extract tranches (name, stated / effective rate) and the maturity table; totals debt, weights the effective rate by size, picks the nearest maturity | tranches, maturities, total_debt_m, wtd_avg_rate, nearest_maturity, source |
| `credit_rating_lookup` 🔌 | Look up a company's credit ratings (S&P, Moody's, Fitch) and outlook | ticker. Reads the pipeline's manually maintained ratings.csv, so ratings can be stale — check as_of_date | Looks the ticker up in the pipeline's ratings.csv (manually maintained); returns None/'N/A' fields and logs a warning when missing | sp_rating, moodys_rating, fitch_rating, outlook, as_of_date (None / 'N/A' when not listed) |

### Bond, rates & credit spreads (`bond_`, 5 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `bond_rating_to_oas_series` | Map a credit rating to its ICE BofA option-adjusted-spread (OAS) tier and FRED series ID | rating on the S&P / Fitch scale ('BBB+') or Moody's scale ('Baa1'). AAA uses the AA series as a proxy | Dictionary map: AAA–AA- / Aaa–Aa3 → BAMLC0A2CAA (AA); A+–A- / A1–A3 → BAMLC0A3CA (A); BBB+–BBB- / Baa1–Baa3 → BAMLC0A4CBBB (BBB); BB+–B- / Ba1–B3 → BAMLH0A0HYM2 (HY) | rating, fred_series, tier (AA, A, BBB or HY (BB and below)) |
| `bond_rating_implied_cost_of_debt` | Compute cost of debt from a risk-free rate plus a credit spread, before and after tax | risk_free_rate and oas_spread as decimals (0.042, 0.012); tax_rate (default 21%). Get the risk-free rate from macro_fred_series('DGS10') or bond_yield_curve_snapshot, and the spread from bond_fetch_all_oas_spreads | Kd = Rf + OAS; after-tax Kd = Kd × (1 − tax rate) | cost_of_debt, after_tax_cost_of_debt, tax_rate |
| `bond_fetch_all_oas_spreads` 🌐 | Fetch today's US corporate credit spreads (ICE BofA OAS) for the AA, A, BBB and high-yield tiers | none. Needs FRED_API_KEY | For each of the 4 ICE BofA OAS series, reads the latest 5 FRED observations (newest first), takes the first non-missing value and divides by 100 (percent → decimal) | {tier: spread as a decimal}, e.g. {"BBB": 0.0105} |
| `bond_yield_spread` | Compute a yield-curve spread (long minus short rate) and what it signals | short_rate and long_rate in percent (4.5 = 4.5%) | Spread (bps) = (long − short) × 100; inverted if < 0; signal: < −100bps deeply inverted, < 0 inverted, < 50 flat, else positive slope | spread_bps, inverted (true/false), signal (plain-language reading) |
| `bond_yield_curve_snapshot` 🌐 | Fetch the latest US Treasury yields (3M, 2Y, 5Y, 10Y, 30Y) and the 10Y−2Y and 10Y−3M spread series | none. Needs FRED_API_KEY | Pulls the last 30 days of FRED TB3MS, DGS2, DGS5, DGS10, DGS30, T10Y2Y, T10Y3M and keeps the latest non-missing value of each | yields {series: value %, date, title}, fetched_date |

### Valuation & cost of capital (`valuation_`, 8 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `valuation_capm_cost_of_equity` | Compute cost of equity with CAPM: risk-free rate + beta × equity risk premium | risk_free_rate, equity_risk_premium as decimals; beta. Get the ERP from valuation_fetch_equity_risk_premium and the risk-free rate from macro_fred_series('DGS10') | Ke = Rf + β × ERP | cost_of_equity (decimal) |
| `valuation_wacc` | Compute the weighted average cost of capital (WACC) from market-value weights | market_cap, total_debt (same unit); cost_of_equity and pre_tax_cost_of_debt as decimals; tax_rate (default 21%; values outside 0–50% fall back to 21%) | We = MktCap/(MktCap + Debt), Wd = Debt/(MktCap + Debt); WACC = We·Ke + Wd·Kd·(1 − t); t falls back to 21% if outside (0, 50%] | wacc, weight_equity, weight_debt, after_tax_cost_of_debt, tax_rate |
| `valuation_multiples` | Compute market cap, enterprise value and valuation multiples: P/E, P/B, P/TBV, EV/EBITDA, EV/Sales | share price, diluted shares; optional net income, book equity, tangible book, total debt, cash, minority interest, preferred, EBITDA, revenue (same currency unit) | MktCap = price × diluted shares; EV = MktCap + debt + minority + preferred − cash; EPS = NI/shares; P/E, P/B, P/TBV = MktCap ÷ NI / book / tangible book; EV/EBITDA, EV/Sales = EV ÷ EBITDA / revenue. A multiple is None when its denominator ≤ 0 | market_cap, enterprise_value (mkt cap + debt + minority + preferred − cash), eps, pe, pb, p_tbv, ev_ebitda, ev_sales (None when the denominator is ≤ 0) |
| `valuation_peer_percentile` | Rank one company's metric within a peer group: percentile, peer median and gap to median | subject_value, peer_values (list); higher_is_better (true for ROE, false for P/E-style metrics where cheaper is better) | Percentile = share of peers below the subject × 100 (flipped to 100 − x when lower is better); peer median from the sorted list; vs_median = subject − median | percentile (0–100), peer_median, n_peers, vs_median |
| `valuation_fetch_equity_risk_premium` 🔌 | Fetch the current implied US equity risk premium published by Damodaran (NYU Stern) | none. Downloads and caches Damodaran's monthly file; falls back to a recent hard-coded value if offline (as_of says so) | Downloads Damodaran's ERPbymonth.xlsx ('Last 12 months data', fallback 'Historical ERP'); uses a local cache if < 3 months old; falls back to cache, then a hard-coded value, if offline | equity_risk_premium (decimal), as_of |
| `valuation_fetch_peer_comparison` 🔌 | Fetch a company's industry peers and compare valuation and quality: P/E, EV/EBITDA, P/B, ROE, revenue growth | ticker (peers auto-derived from Yahoo Finance industry data) | Peers = yfinance Industry(industryKey).top_companies (peers.csv fallback); P/E, EV/EBITDA, P/B, ROE, revenue growth from yfinance .info for subject and peers; peer median and percentile per metric (inverted for multiples so cheaper = higher); same-day SQLite cache | peer list with metrics, peer medians and the company's percentile rank on each metric |
| `valuation_fetch_analyst_targets` 🔌 | Fetch sell-side analyst price targets versus the current share price | ticker | yfinance Ticker.analyst_price_targets snapshot; upside_pct = (mean target − current)/current | current, low, median, mean, high (price targets), upside_pct (to mean, decimal), fetched_date |
| `valuation_fetch_estimate_revisions` 🔌 | Fetch how consensus EPS and revenue estimates have changed over the last 30, 60 and 90 days | ticker | yfinance eps_trend (current vs 7/30/60/90 days ago) and revenue_estimate for current quarter, current year, next year; trend Rising / Falling if EPS moved > ±1% vs 90 days ago, else Stable | per period (current / next quarter, current / next year): EPS and revenue consensus now vs 30 / 60 / 90 days ago, trend (Rising / Falling / Stable), pct_change |

### Equity fundamentals (`equity_`, 11 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `equity_margins` | Compute profitability margins: gross, operating, EBITDA, net and free-cash-flow margin | revenue; optional gross profit, operating income, EBITDA, net income, free cash flow (same unit) | Each margin = line item / revenue. Gross margin is dropped (with a note) if it equals operating margin (not reported separately) or exceeds 100% | gross_margin, operating_margin, ebitda_margin, net_margin, fcf_margin (decimals), note. Gross margin is None when it equals operating margin (not reported separately) or exceeds 100% (data error) |
| `equity_returns` | Compute return on equity (ROE), return on assets (ROA) and a return on invested capital (ROIC) proxy | net income, total assets, equity; optional prior-year equity (ROE then uses average equity), operating income and total debt (for ROIC), tax_rate (default 21%) | ROE = NI / average equity (equity only if no prior; None if ≤ 0); ROA = NI / total assets; ROIC proxy = OI × (1 − t) / (equity + debt), or / total assets when equity ≤ 0 or no debt | roe (None if equity ≤ 0), roa, roic_proxy (operating income × (1 − tax) / (equity + debt), or / total assets when equity ≤ 0) |
| `equity_growth` | Compute year-on-year growth and the compound annual growth rate (CAGR) of any metric over several years | values ordered newest first, e.g. [FY25, FY24, FY23]. YoY is skipped across a sign change or from zero; CAGR needs ≥ 3 values and a positive start and end | YoY % = (cur − prev)/\|prev\| × 100, skipped if prev is 0 / missing or the sign flips; CAGR = (newest / oldest)^(1/(n−1)) − 1 over valid values, needs ≥ 3 and both ends > 0 | yoy_pct (list, newest first), cagr (decimal), n_years |
| `equity_operating_leverage` | Compute the degree of operating leverage: % change in operating income per 1% change in revenue | revenue and operating income for this year and the prior year; distortion_threshold (default 15x) | DOL = (%Δ operating income, on \|prior OI\|) ÷ (%Δ revenue); non_representative = \|DOL\| > threshold | operating_leverage, non_representative (true when \|ratio\| > threshold — the margin swung on a low base) |
| `equity_efficiency` | Compute asset and inventory efficiency: asset turnover, inventory turnover and days sales of inventory (DSI) | revenue, total assets; optional COGS and inventory (same unit) | Asset turnover = revenue / total assets; inventory turnover = COGS / inventory; DSI = inventory / COGS × 365 (only when both > 0) | asset_turnover, inventory_turnover, dsi_days (inventory metrics are None when inventory ≤ 0 or COGS ≤ 0) |
| `equity_free_cash_flow` | Compute free cash flow (operating cash flow − capex) and FCF yield | operating cash flow, capital expenditures (sign ignored); optional acquisitions, market cap, enterprise value | FCF = OCF − \|capex\|; FCF ex-acquisitions = FCF − \|acquisitions\|; FCF yield = FCF / market cap; FCF/EV = FCF / EV | free_cash_flow, fcf_ex_acquisitions, fcf_yield (FCF / market cap), fcf_to_ev |
| `equity_dividend_analysis` | Analyse a dividend record: dividend per share, growth streak, CAGR, payout ratios, coverage and a 0–100 safety score | lists ordered newest first, same length: dividends paid, diluted shares, net income, payout base (FCF by default; AFFO for REITs; net income for banks); payout_base_label to name the base | Per year: DPS = dividends / shares; payout = dividends / base and / NI; coverage = base / dividends. Streak = consecutive YoY DPS rises from newest; CAGR over all years. Score starts at 50: +20 payout < 50%, +10 < 75%, −10 > 90%, −20 > 100%; +15 streak ≥ 5, +10 ≥ 3; +10 CAGR > 5%, +5 > 3%; −10 latest cut; −20 no dividends; clamped 0–100 | dps, dps_yoy_pct, consecutive_growth_years, dps_cagr_pct, payout ratios (%), dividend_coverage, dividend_safety_score (higher = safer) |
| `equity_fetch_company_overview` 🔌 | Fetch a company's business description and a breakdown of revenue by segment | ticker | Business summary from yfinance .info longBusinessSummary; segment revenue from the latest 10-K's dimensional XBRL via edgartools (experimental, best effort) | summary (business description from Yahoo Finance), segments and period (best-effort from SEC XBRL; may be missing) |
| `equity_fetch_insider_transactions` 🔌 | Fetch open-market insider buying and selling (SEC Form 4) for a US company | ticker; lookback_days (default 90) | Parses SEC Form 4 filings in the lookback window with edgartools; counts open-market buys / sells only (option exercises, RSU vesting, gifts ignored); net value = buys − sells; cluster buying = ≥ 3 distinct non-10b5-1 buyers. Cached in SQLite | buy_count, sell_count, buy_value, sell_value, net_value, cluster_buying (≥ 3 insiders bought), transactions [{date, insider_name, position, transaction BUY/SELL, shares, price, value}] |
| `equity_fetch_institutional_ownership` 🔌 | Fetch the largest institutional shareholders (13-F holders) and how holdings changed | ticker | yfinance snapshot of the top-10 institutional holders, % institutional and % insider; stored per run in SQLite so 1-year and 3-year changes in shares and % can be computed once history exists | top holders with shares and % held, plus changes versus snapshots stored on earlier calls |
| `equity_fetch_short_interest` 🔌 | Fetch current short interest for a stock: shares sold short, % of float and days to cover | ticker | yfinance .info FINRA fields: sharesShort, shortPercentOfFloat, shortRatio (= days to cover); history kept in SQLite | the current short-interest snapshot (stored locally on each call to build a history) |

### Earnings quality (`earnings_quality_`, 5 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `earnings_quality_sbc` 🌐 | Measure share-based compensation (SBC) as a share of revenue and gross profit over 3 years | ticker (US SEC filer) | SEC XBRL ShareBasedCompensation, Revenues (or RevenueFromContractWithCustomer…) and GrossProfit from the last 3 10-Ks, matched by fiscal year; SBC % of revenue and of gross profit; flag on the latest year: > 15% red, > 8% watch, else clean | yearly SBC, % of revenue, % of gross profit, trend, flag (clean / watch > 8% / red flag > 15% of revenue) |
| `earnings_quality_gaap_vs_nongaap` 🌐 | Fetch 3 years of the GAAP lines companies usually add back in non-GAAP earnings | ticker (US SEC filer) | Pulls the usual add-back lines from SEC XBRL for the last 3 annual periods: NetIncomeLoss, OperatingIncomeLoss, ShareBasedCompensation, R&D, RestructuringCharges, DepreciationDepletionAndAmortization. No adjustment is computed | net income, operating income, SBC, R&D, restructuring charges, D&A by year (SEC XBRL) |
| `earnings_quality_accruals` 🌐 | Measure earnings quality: the accruals ratio and how much profit turns into cash | ticker (US SEC filer) | From SEC XBRL per fiscal year: accruals ratio = (NI − OCF) / total assets × 100; FCF = OCF − \|capex\|; cash conversion = FCF / NI; flag: > 5% red, > 2% watch | accruals_by_year [{fiscal_year, net_income, operating_cash_flow, free_cash_flow, accruals_ratio_pct, fcf_to_net_income, flag}] |
| `earnings_quality_deferred_revenue` 🌐 | Fetch the trend in deferred revenue (cash collected before it is earned) | ticker (US SEC filer) | SEC XBRL DeferredRevenueCurrent and Revenues for the last 4 years, matched by year; deferred revenue % of revenue | deferred_revenue_trend [{fiscal_year, deferred_revenue, total_revenue, deferred_as_pct_revenue}] |
| `earnings_quality_goodwill` 🌐 | Measure goodwill as a share of total assets, an indicator of write-down (impairment) risk | ticker (US SEC filer) | SEC XBRL Goodwill, IntangibleAssetsNetExcludingGoodwill and Assets per year; goodwill % of assets and (goodwill + intangibles) % of assets; flag: goodwill > 50% red, > 30% watch | goodwill_analysis [{fiscal_year, goodwill, intangibles_excl_goodwill, total_assets, goodwill_pct_assets, total_intangibles_pct_assets, flag}] |

### Technical analysis (`technical_`, 8 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `technical_rsi` | Compute the Relative Strength Index (RSI), a 0–100 momentum oscillator | closing prices ordered oldest first; period (default 14). Uses simple averages of gains / losses, not Wilder smoothing | Daily changes split into gains and losses; avg gain and avg loss = simple mean of the last `period` changes; RSI = 100 − 100/(1 + avg gain/avg loss); 100 if no losses. None if fewer than period + 1 prices | rsi, period |
| `technical_sma` | Compute a simple moving average of the most recent prices | prices ordered oldest first; period | Mean of the last `period` prices; None if too few | sma, period |
| `technical_ema` | Compute an exponential moving average, which weights recent prices more heavily | prices ordered oldest first; period | Seed with the SMA of the first `period` prices, then EMA = (price − EMA) × 2/(period + 1) + EMA through the rest | ema, period |
| `technical_macd` | Compute MACD (moving average convergence divergence): MACD line, signal line, histogram and crossover | closing prices ordered oldest first; fast (12), slow (26), signal (9) periods. Needs ≥ slow + signal prices | MACD line = EMA(fast) − EMA(slow); signal = EMA(signal) of the MACD line; histogram = MACD − signal; crossover Bullish if MACD > signal; momentum Strengthening if histogram > 0 | macd_line, signal_line, histogram, crossover (Bullish / Bearish), momentum (Strengthening / Weakening) |
| `technical_bollinger_bands` | Compute Bollinger Bands: a moving average with bands two standard deviations above and below | prices ordered oldest first; period (20); num_std (2) | Middle = SMA(period); σ = population std dev of the same window; upper / lower = middle ± num_std·σ; bandwidth = (upper − lower)/middle × 100; %B = (price − lower)/(upper − lower); position vs bands | upper_band, middle_band, lower_band, current_price, bandwidth_pct, percent_b (0 = lower band, 1 = upper band), position |
| `technical_atr` | Compute the Average True Range (ATR), the average daily trading range — a volatility measure in price terms | highs, lows and closes, ordered oldest first, same length; period (14) | True range = max(high − low, \|high − prev close\|, \|low − prev close\|); ATR = simple mean of the last `period` true ranges | atr (in price units), period |
| `technical_fetch_price_context` 🔌 | Fetch a stock's recent price context: 52-week range and position, 30 / 90 / 200-day moving averages and volume | ticker (Yahoo Finance symbol) | yfinance 1-year daily history: 52-week high / low and position = (price − low)/(high − low); SMA 30 / 90 / 200 and % distance; last volume vs 90-day average | current price, 52-week high / low and position, SMA 30 / 90 / 200 vs price, volume vs 90-day average |
| `technical_fetch_momentum` 🔌 | Fetch total returns over 1m, 3m, 6m, 12m, 3y and 5y versus the S&P 500 (SPY), the sector ETF and industry peers | ticker; sector (e.g. 'Technology', 'Energy', 'Financials'; 'General' skips the sector ETF) | yfinance 5-year daily closes; return = close[-1]/close[-N] − 1 for N = 21, 63, 126, 252, 756, 1260 trading days; compared with SPY and the sector SPDR ETF; peer rank = percentile vs yfinance industry top companies | returns by horizon for the stock, SPY, sector ETF and peers, and the stock's percentile rank among peers |

### Quantitative risk & statistics (`quant_`, 8 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `quant_historical_volatility` | Compute realised (historical) volatility from daily prices | daily prices ordered oldest first; annualize (default true, × √252) | Log returns ln(Pt/Pt−1); sample std dev (n − 1); × √252 when annualised | volatility (decimal, e.g. 0.25 = 25% a year), annualized |
| `quant_max_drawdown` | Compute the largest peak-to-trough fall in a price series | prices ordered oldest first | Running peak; drawdown = (price − peak)/peak; reports the most negative value × 100 with peak and trough indices | max_drawdown_pct (negative, e.g. −30.5), peak_index, trough_index |
| `quant_value_at_risk` | Compute historical Value at Risk (VaR): the loss threshold not exceeded at a given confidence | periodic returns as decimals (≥ 20 observations), oldest first; confidence (default 0.95) | Historical method: sort returns, VaR = return at index int((1 − confidence) × n). None if < 20 returns | var (a return, e.g. −0.025 = 2.5% loss), confidence |
| `quant_beta` | Compute a stock's beta against a benchmark, with annualised alpha and R² | asset_returns and benchmark_returns as decimals, same length (≥ 30), oldest first | OLS of asset on benchmark: β = cov/var(benchmark) (sample); α = mean(asset) − β·mean(bench), annualised × 252; R² = 1 − SSres/SStot; standard error of β | beta, alpha_annualized, r_squared, standard_error, n_observations, interpretation |
| `quant_correlation` | Compute the Pearson correlation between two series | two series of equal length (≥ 10), ideally returns, oldest first | Pearson r = sample cov / (σa·σb); R² = r²; label: > 0.7 strong, > 0.3 moderate, > −0.3 weak, > −0.7 moderate negative, else strong negative | correlation (−1 to 1), r_squared, n_observations, interpretation |
| `quant_skewness_kurtosis` | Compute the skewness and excess kurtosis of a return distribution | returns as decimals (≥ 20) | Population moments: skew = mean(z³), excess kurtosis = mean(z⁴) − 3; normal if \|skew\| < 0.5 and \|kurt\| < 1, moderate if < 1 and < 3, else highly non-normal | skewness, excess_kurtosis, n_observations, normality_flag |
| `quant_linear_regression` | Fit an ordinary least squares line y = a + b·x and test whether the slope is significant | x and y series of equal length (≥ 10); optional labels | OLS: b = Sxy/Sxx, a = ȳ − b·x̄; R²; SE(b) = √(SSres/(n−2)/Sxx); t = b/SE; significance banded by \|t\| (> 3 p < 0.01, > 2 p < 0.05, > 1.65 p < 0.10) | alpha_intercept, beta_slope, r_squared, t_statistic, p_value_approx, standard_error_beta, interpretation |
| `quant_z_score` | Compute how many standard deviations the current value sits from its historical average | current_value; historical_values (≥ 10) | z = (current − mean)/population std dev of history; percentile band by \|z\|: > 3 extreme, > 2 very elevated, > 1.5 elevated, > 1 above / below average, else near average | z_score, historical_mean, historical_std, percentile_label, interpretation |

### Macro-economic data (`macro_`, 9 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `macro_fred_series` 🌐 | Fetch any US economic or market time series from FRED (Federal Reserve Economic Data) | series_id; optional observation_start / observation_end as 'YYYY-MM-DD'. Needs FRED_API_KEY | FRED API: series metadata (title, units, frequency) + observations between the dates; missing ('.') values skipped | title, units, frequency, observations [{date, value}], summary stats |
| `macro_recession_indicators` 🌐 | Fetch a US recession dashboard from FRED in one call | none. Needs FRED_API_KEY | Latest FRED values of T10Y3M, SAHM, UNRATE, PAYEMS, INDPRO, NFCI, STLFSI4, each with a description; a failed series returns its own error | latest values of the 10Y−3M spread, Sahm rule, unemployment, payrolls, industrial production and financial-stress / conditions indices |
| `macro_imf_weo_indicator` 🌐 | Fetch an IMF World Economic Outlook indicator, including IMF forecasts, for several countries | indicator_code ('NGDP_RPCH' real GDP growth, 'PCPIPCH' inflation, 'LUR' unemployment, 'BCA_NGDPD' current account % GDP); countries as ISO-3 codes (e.g. ['MYS', 'SGP']; default 10 major economies). No key needed | IMF DataMapper API /{indicator}; for each requested country sorts the years newest first and reports the latest value and the next-year IMF projection | values by country and year (actuals and projections) |
| `macro_worldbank_data` 🌐 | Fetch annual World Bank indicators for one or more countries | countries as 2-letter ISO codes (e.g. ['MY', 'SG']; default 10 major economies); indicators as World Bank codes (e.g. 'NY.GDP.MKTP.KD.ZG'; default 6 core macro indicators); most_recent_values (years, default 5). No key needed | World Bank API v2, one request per indicator for all countries (';'-joined), most recent N annual values each | values by indicator, country and year |
| `macro_oecd_leading_indicators` 🌐 | Fetch OECD Composite Leading Indicators (CLI), which signal turning points in the economy about 6–9 months ahead | countries as ISO-3 codes (default 20 major economies incl. CHN, IND); months_back (24). No key needed | OECD SDMX DF_CLI dataflow (monthly, amplitude-adjusted, 100 = long-term trend) as CSV; per country: latest CLI, value 6 months earlier, trend = expanding if latest > 6 months ago else contracting | per country latest_period, latest_cli, trend; signal_summary (expanding vs contracting countries); interpretation |
| `macro_oecd_economic_outlook` 🌐 | Fetch OECD Economic Outlook GDP growth projections | countries as ISO-3 codes (default 10 OECD economies); years_back (2). No key needed | OECD SDMX national-accounts dataflow DF_NAAG_I (annual real GDP growth, B1GQ_R_GR) as CSV from (this year − years_back); per country, newest year first | GDP growth projections by country and year |
| `macro_ecb_policy_rates` 🌐 | Fetch European Central Bank policy rates: deposit facility rate and main refinancing rate | months_back (default 24). No key needed | ECB SDMX FM dataflow, monthly: deposit facility rate (KR.DFR.LEV) and main refinancing rate (KR.MRR_RT.LEV); latest value and history | deposit_facility_rate, main_refinancing_rate (recent observations), interpretation |
| `macro_ecb_inflation` 🌐 | Fetch euro-area HICP inflation, headline and core (excluding food and energy) | months_back (default 24). No key needed | ECB SDMX ICP dataflow, annual rate of change: headline HICP (ICP/M.U2.N.000000.4.ANR) and core excl. food & energy (ICP/M.U2.N.XEF000.4.ANR) | headline_hicp, core_hicp (recent observations), interpretation |
| `macro_ecb_m3_money_supply` 🌐 | Fetch euro-area M3 money supply annual growth | months_back (default 24). No key needed | ECB SDMX BSI dataflow (BSI/M.U2.Y.V.M30.X.1.U2.2300.Z01.A): M3 annual growth rate, latest and history | recent M3 annual growth observations, interpretation |

### SEC filings (`filings_`, 2 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `filings_recent` 🌐 | List a US company's recent SEC filings with dates and links | ticker; optional form_types filter, e.g. ['10-K', '8-K']. Set SEC_IDENTITY ('Name email') | Ticker → CIK via sec.gov company_tickers.json; reads the data.sec.gov submissions feed, filters by form type with a per-form cap, and builds the primary-document and EDGAR viewer links | filings [{form, date, accession_number, url}] |
| `filings_specific_fact` 🌐 | Fetch the reported history of one financial line item from SEC XBRL data (annual and quarterly) | ticker; concept (XBRL tag name); taxonomy (default 'us-gaap'; 'ifrs-full' for IFRS filers). Set SEC_IDENTITY | Ticker → CIK; data.sec.gov companyconcept/{taxonomy}/{concept}; returns every reported value with period end, form and filing date | values [{end_date, value, form (10-K / 10-Q), filed}], newest first, up to 16 periods |

### Full pipeline runs (`pipeline_`, 2 tools)

| Tool | What it does | Inputs | Logic | Output |
|---|---|---|---|---|
| `pipeline_equity_snapshot` 🔌 | Run the full equity analysis for a US-listed company and return all results as data (no PDF) | ticker; optional sector (auto-detected from the SEC industry code when omitted). Slow: tens of seconds | EquityAnalystOrchestrator.run_data_only: loads up to 5 years of SEC XBRL financials, then runs the Fundamental, Risk, Valuation, Trend-commentary and Guidance agents (the same formulas as the credit_ / equity_ / valuation_ tools) and returns their outputs | ticker, sector, market_cap, periods, fundamental, risk, valuation, commentary, guidance, track_analysis, execution_quality, communication_quality, management_quality |
| `pipeline_pdf_brief` 🔌 | Generate the multi-page PDF equity research brief for a US-listed company | ticker; optional sector, author (printed on the report), output_dir (default ~/EquityReports). Slow | EquityAnalystOrchestrator.run: the same steps as pipeline_equity_snapshot, then renders the multi-page PDF with ReportLab into output_dir | pdf_path |

<!-- CATALOG:END -->

## What was left out, and why

**Duplicates removed (one version kept):**

| Removed | Kept instead |
|---|---|
| `filings_insider_form4_list` (Form 4 links only) | `equity_fetch_insider_transactions` (parsed buys / sells) |
| `filings_company_facts` (entire XBRL dump) | `filings_specific_fact` (one concept's time series) |
| `earnings_quality_debt_structure` | `credit_fetch_debt_schedule` (+ `credit_leverage_ratios` for coverage) |
| `bond_fetch_risk_free_rate` | `macro_fred_series('DGS10')` or `bond_yield_curve_snapshot` |
| `bond_fetch_oas_spread` (one tier) | `bond_fetch_all_oas_spreads` + `bond_rating_to_oas_series` |
| `macro_fred_multiple_series` | `macro_fred_series` (one call per series, with date range) |
| `macro_ecb_snapshot` | `macro_ecb_policy_rates`, `macro_ecb_inflation`, `macro_ecb_m3_money_supply` |
| `macro_imf_weo_snapshot` | `macro_imf_weo_indicator` (any indicator, any countries) |
| `macro_worldbank_indicator` + `macro_worldbank_snapshot` | merged into `macro_worldbank_data` (any countries × indicators) |

**Not included:**

- **fin-research-agent data providers that need paid or extra keys** (Financial Modeling Prep, Finnhub, Polygon,
  Alpha Vantage, NewsAPI, OpenFIGI): they fetch raw data the pipeline already covers through SEC EDGAR and
  yfinance, rather than doing analysis.
- **fin-research-agent's LLM agents and prompts** (`agents/`, `prompts/`): they're report-writing workflows,
  not reusable functions.
- **Pipeline internals that need a parsed filing object** (`FundamentalAgent`, `RiskAgent`, `ValuationAgent`,
  `TrendCommentaryAgent`, `GuidanceAgent`): available together through `pipeline_equity_snapshot`; their
  formulas are exposed individually as the calculator tools above.
- **The Bursa Equity Pipeline** (Malaysian annual reports): a candidate for a later `bursa_` domain.

## Testing

```bash
pip install -e ".[dev]" && pytest -q
```

The offline suite (20 tests) checks every calculator against hand-worked values, the vendored maths, that all
70 tools register with descriptions, that every tool is wrapped by the error catcher (bad inputs return
`{"error": ...}` instead of raising), that no removed duplicate is still registered, that every description has all five sections, and the message when the
pipeline path is missing. A stdio
round-trip with the official MCP client was also checked. Live data tools were wired and import-tested, but
not exercised against SEC, Yahoo Finance, FRED, IMF, World Bank, OECD or ECB from the build environment
(outbound network blocked there) — run a few against real tickers before relying on them.

## Credits and licence

- Pipeline formulas and wrappers: © Lai Su Cheun — Equity Snapshot Pipeline.
- `src/financial_toolbox/_vendor/fin_research_agent/`: © 2025 AntiGravity Projects, MIT licence (copy in that
  folder; upstream commit in `UPSTREAM_COMMIT.txt`).
- This package: MIT.
