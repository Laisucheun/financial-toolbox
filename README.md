# financial-toolbox

An MCP (Model Context Protocol) server that turns the analysis functions from the
**[Equity Snapshot Pipeline](https://github.com/Laisucheun/Equity_Snapshot_Pipeline)** and the
financial-analysis tools from **[fin-research-agent](https://github.com/Schadenfreunde/fin-research-agent)**
into **67 reusable tools** (one version of each function), grouped by domain: credit, bond, valuation, equity, earnings quality,
technical, quant, macro, SEC filings and full pipeline runs.

Any MCP client (Claude Desktop, Claude Code, other agents) can call them.

## How the tools are built

| Kind | What it means | Needs |
|---|---|---|
| **Pipeline logic (standalone)** | Pure calculator re-implementing the Equity Snapshot Pipeline's formulas and guards (Altman Z, WACC, ROIC proxy, CAGR rules, red-flag thresholds, debt-maturity WAM, dividend safety score). Takes numbers, returns numbers. | Nothing |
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
Inputs:   <units, ordering, where to get each input>
Returns:  <the keys that come back>
Related:  <neighbouring tools, e.g. the fetch tool that feeds this calculator>
Source:   pipeline logic (standalone) / pipeline (needs EQUITY_PIPELINE_PATH) / fin-research-agent
```

The descriptions live in `scripts/descriptions.py`; run `python scripts/descriptions.py` to write them into the
tool docstrings, then `python scripts/gen_catalog.py` to refresh the catalog below. A test fails if any tool
is missing a section or points to a tool that doesn't exist.

## Tool catalog

Regenerate this section with `python scripts/gen_catalog.py` after adding tools.
A function becomes a tool automatically when it lives in a domain module and its name starts with the domain prefix.

<!-- CATALOG:START -->
### Credit & solvency (`credit_`, 9 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `credit_altman_z_score` | Compute the Altman Z-score, a bankruptcy-risk score for a non-financial company, and its zone. | judging a company's distress / default risk from its balance sheet and income statement | pipeline logic (standalone) |
| `credit_liquidity_ratios` | Compute short-term liquidity: current ratio, quick ratio, cash ratio and working capital. | checking whether a company can meet obligations due within a year | pipeline logic (standalone) |
| `credit_leverage_ratios` | Compute leverage and debt-service ratios: D/E, debt-to-capital, net debt/EBITDA and interest coverage. | assessing how indebted a company is and whether earnings cover interest | pipeline logic (standalone) |
| `credit_is_derived_cost_of_debt` | Estimate a company's blended cost of debt from its own financials: interest expense / average total debt. | no credit rating is available, or to cross-check a rating-implied cost of debt | pipeline logic (standalone) |
| `credit_debt_maturity_profile` | Analyse a debt maturity schedule: maturity wall, weighted-average maturity (WAM) and refinancing-risk flags. | checking refinancing risk — whether a lot of debt falls due in one year or a short window | pipeline logic (standalone) |
| `credit_red_flags` | Screen a company's metrics against red-flag thresholds and explain each breach in plain language. | summarising what looks risky after computing ratios (liquidity, leverage, coverage, distress, margins, growth, valuation) | pipeline logic (standalone) |
| `credit_fetch_debt_schedule` | Fetch a US-listed company's debt data from SEC XBRL: total, current and non-current debt, maturity schedule and interest expense. | you need real debt figures or a maturity schedule for a US filer | pipeline |
| `credit_fetch_debt_note` | Parse the debt note of a company's latest 10-K into individual borrowings. | you need tranche-level detail (coupon, maturity, size) or a weighted-average interest rate | pipeline |
| `credit_rating_lookup` | Look up a company's credit ratings (S&P, Moody's, Fitch) and outlook. | you need a rating to pick a credit spread or describe credit quality | pipeline |

### Bond, rates & credit spreads (`bond_`, 5 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `bond_rating_to_oas_series` | Map a credit rating to its ICE BofA option-adjusted-spread (OAS) tier and FRED series ID. | turning a rating into a credit spread for cost of debt or bond pricing | pipeline logic (standalone) |
| `bond_rating_implied_cost_of_debt` | Compute cost of debt from a risk-free rate plus a credit spread, before and after tax. | building WACC or pricing debt for a rated company | pipeline logic (standalone) |
| `bond_fetch_all_oas_spreads` | Fetch today's US corporate credit spreads (ICE BofA OAS) for the AA, A, BBB and high-yield tiers. | you need a current credit spread, or to see how wide spreads are across ratings | pipeline logic (standalone) |
| `bond_yield_spread` | Compute a yield-curve spread (long minus short rate) and what it signals. | checking curve slope or inversion, e.g. 10Y − 2Y or 10Y − 3M, as a recession signal | fin-research-agent |
| `bond_yield_curve_snapshot` | Fetch the latest US Treasury yields (3M, 2Y, 5Y, 10Y, 30Y) and the 10Y−2Y and 10Y−3M spread series. | you need current government bond yields, a risk-free rate, or the shape of the curve | fin-research-agent |

### Valuation & cost of capital (`valuation_`, 8 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `valuation_capm_cost_of_equity` | Compute cost of equity with CAPM: risk-free rate + beta × equity risk premium. | setting the discount rate for equity or the equity part of WACC | pipeline logic (standalone) |
| `valuation_wacc` | Compute the weighted average cost of capital (WACC) from market-value weights. | discounting company cash flows (DCF) or setting a hurdle rate. Not meaningful for banks or insurers | pipeline logic (standalone) |
| `valuation_multiples` | Compute market cap, enterprise value and valuation multiples: P/E, P/B, P/TBV, EV/EBITDA, EV/Sales. | valuing a company relative to its earnings, book value or sales, or comparing with peers | pipeline logic (standalone) |
| `valuation_peer_percentile` | Rank one company's metric within a peer group: percentile, peer median and gap to median. | you have a metric for the company and its peers and want to know where it stands | pipeline logic (standalone) |
| `valuation_fetch_equity_risk_premium` | Fetch the current implied US equity risk premium published by Damodaran (NYU Stern). | you need an ERP for CAPM / cost of equity | pipeline |
| `valuation_fetch_peer_comparison` | Fetch a company's industry peers and compare valuation and quality: P/E, EV/EBITDA, P/B, ROE, revenue growth. | you need a peer table or relative-valuation context without supplying peers yourself | pipeline |
| `valuation_fetch_analyst_targets` | Fetch sell-side analyst price targets versus the current share price. | you want consensus target prices or the implied upside / downside | pipeline |
| `valuation_fetch_estimate_revisions` | Fetch how consensus EPS and revenue estimates have changed over the last 30, 60 and 90 days. | checking whether analysts are revising forecasts up or down (earnings momentum) | pipeline |

### Equity fundamentals (`equity_`, 11 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `equity_margins` | Compute profitability margins: gross, operating, EBITDA, net and free-cash-flow margin. | analysing how much of each sale becomes profit or cash | pipeline logic (standalone) |
| `equity_returns` | Compute return on equity (ROE), return on assets (ROA) and a return on invested capital (ROIC) proxy. | judging how efficiently a company turns capital into profit | pipeline logic (standalone) |
| `equity_growth` | Compute year-on-year growth and the compound annual growth rate (CAGR) of any metric over several years. | measuring growth in revenue, earnings, dividends or any series | pipeline logic (standalone) |
| `equity_operating_leverage` | Compute the degree of operating leverage: % change in operating income per 1% change in revenue. | assessing how sensitive profits are to sales, or explaining a profit swing | pipeline logic (standalone) |
| `equity_efficiency` | Compute asset and inventory efficiency: asset turnover, inventory turnover and days sales of inventory (DSI). | checking how hard assets work or how long stock sits before it sells | pipeline logic (standalone) |
| `equity_free_cash_flow` | Compute free cash flow (operating cash flow − capex) and FCF yield. | measuring the cash a company generates after investment, or valuing it on cash flow | pipeline logic (standalone) |
| `equity_dividend_analysis` | Analyse a dividend record: dividend per share, growth streak, CAGR, payout ratios, coverage and a 0–100 safety score. | judging whether a dividend is sustainable and growing | pipeline logic (standalone) |
| `equity_fetch_company_overview` | Fetch a company's business description and a breakdown of revenue by segment. | you need to know what a company does and where its revenue comes from | pipeline |
| `equity_fetch_insider_transactions` | Fetch open-market insider buying and selling (SEC Form 4) for a US company. | checking whether directors and officers are buying or selling their own shares | pipeline |
| `equity_fetch_institutional_ownership` | Fetch the largest institutional shareholders (13-F holders) and how holdings changed. | checking who owns the stock and whether big funds are adding or trimming | pipeline |
| `equity_fetch_short_interest` | Fetch current short interest for a stock: shares sold short, % of float and days to cover. | gauging bearish positioning or squeeze risk | pipeline |

### Earnings quality (`earnings_quality_`, 5 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `earnings_quality_sbc` | Measure share-based compensation (SBC) as a share of revenue and gross profit over 3 years. | checking how much employee stock pay dilutes shareholders or flatters cash flow (common in tech) | fin-research-agent |
| `earnings_quality_gaap_vs_nongaap` | Fetch 3 years of the GAAP lines companies usually add back in non-GAAP earnings. | estimating how far 'adjusted' earnings sit above GAAP earnings | fin-research-agent |
| `earnings_quality_accruals` | Measure earnings quality: the accruals ratio and how much profit turns into cash. | testing whether reported profit is backed by cash (high accruals = lower quality) | fin-research-agent |
| `earnings_quality_deferred_revenue` | Fetch the trend in deferred revenue (cash collected before it is earned). | analysing subscription / SaaS companies, where growing deferred revenue signals future sales | fin-research-agent |
| `earnings_quality_goodwill` | Measure goodwill as a share of total assets, an indicator of write-down (impairment) risk. | a company has grown by acquisition and you want to know how much of its asset base is goodwill | fin-research-agent |

### Technical analysis (`technical_`, 8 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `technical_rsi` | Compute the Relative Strength Index (RSI), a 0–100 momentum oscillator. | checking whether a stock looks overbought (> 70) or oversold (< 30) | fin-research-agent |
| `technical_sma` | Compute a simple moving average of the most recent prices. | identifying trend direction or support / resistance (e.g. 50- or 200-day average) | fin-research-agent |
| `technical_ema` | Compute an exponential moving average, which weights recent prices more heavily. | you want a trend line that reacts faster than a simple moving average | fin-research-agent |
| `technical_macd` | Compute MACD (moving average convergence divergence): MACD line, signal line, histogram and crossover. | spotting trend changes and momentum shifts | fin-research-agent |
| `technical_bollinger_bands` | Compute Bollinger Bands: a moving average with bands two standard deviations above and below. | judging whether price is stretched relative to recent volatility, or volatility is contracting | fin-research-agent |
| `technical_atr` | Compute the Average True Range (ATR), the average daily trading range — a volatility measure in price terms. | setting stop-loss distances or position sizes, or comparing day-to-day volatility | fin-research-agent |
| `technical_fetch_price_context` | Fetch a stock's recent price context: 52-week range and position, 30 / 90 / 200-day moving averages and volume. | you need a quick read of where the price sits versus its range and trend, without supplying prices | pipeline |
| `technical_fetch_momentum` | Fetch total returns over 1m, 3m, 6m, 12m, 3y and 5y versus the S&P 500 (SPY), the sector ETF and industry peers. | checking relative performance — is the stock beating its market, sector and peers? | pipeline |

### Quantitative risk & statistics (`quant_`, 8 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `quant_historical_volatility` | Compute realised (historical) volatility from daily prices. | measuring how much a price moves, for risk sizing or comparing assets | fin-research-agent |
| `quant_max_drawdown` | Compute the largest peak-to-trough fall in a price series. | describing worst-case historical loss for a stock, fund or portfolio | fin-research-agent |
| `quant_value_at_risk` | Compute historical Value at Risk (VaR): the loss threshold not exceeded at a given confidence. | estimating a bad-day loss for a position or portfolio | fin-research-agent |
| `quant_beta` | Compute a stock's beta against a benchmark, with annualised alpha and R². | you need market sensitivity for CAPM, or to compare how risky a stock is versus the index | fin-research-agent |
| `quant_correlation` | Compute the Pearson correlation between two series. | checking diversification between assets, or how closely a stock tracks a factor (e.g. oil price) | fin-research-agent |
| `quant_skewness_kurtosis` | Compute the skewness and excess kurtosis of a return distribution. | checking tail risk — whether big losses or extreme moves happen more often than a normal distribution implies | fin-research-agent |
| `quant_linear_regression` | Fit an ordinary least squares line y = a + b·x and test whether the slope is significant. | estimating the relationship between two variables (e.g. stock returns vs oil, sales vs GDP) | fin-research-agent |
| `quant_z_score` | Compute how many standard deviations the current value sits from its historical average. | judging whether a reading (valuation multiple, spread, indicator) is unusually high or low versus history | fin-research-agent |

### Macro-economic data (`macro_`, 9 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `macro_fred_series` | Fetch any US economic or market time series from FRED (Federal Reserve Economic Data). | you need a specific macro series — inflation (CPIAUCSL), unemployment (UNRATE), 10Y yield (DGS10), Fed funds (FEDFUNDS), GDP (GDPC1), etc | fin-research-agent |
| `macro_recession_indicators` | Fetch a US recession dashboard from FRED in one call. | assessing where the US business cycle stands or recession risk | fin-research-agent |
| `macro_imf_weo_indicator` | Fetch an IMF World Economic Outlook indicator, including IMF forecasts, for several countries. | comparing growth, inflation, unemployment or current accounts across countries, with forward projections | fin-research-agent |
| `macro_worldbank_data` | Fetch annual World Bank indicators for one or more countries. | you need long-run country data — GDP growth, inflation, unemployment, current account, government debt, trade — e.g. for country risk | fin-research-agent |
| `macro_oecd_leading_indicators` | Fetch OECD Composite Leading Indicators (CLI), which signal turning points in the economy about 6–9 months ahead. | anticipating expansions or slowdowns across major economies | fin-research-agent |
| `macro_oecd_economic_outlook` | Fetch OECD Economic Outlook GDP growth projections. | you need the OECD's growth forecasts for major economies | fin-research-agent |
| `macro_ecb_policy_rates` | Fetch European Central Bank policy rates: deposit facility rate and main refinancing rate. | you need euro-area interest-rate policy or its recent path | fin-research-agent |
| `macro_ecb_inflation` | Fetch euro-area HICP inflation, headline and core (excluding food and energy). | analysing euro-area inflation versus the ECB's 2% target | fin-research-agent |
| `macro_ecb_m3_money_supply` | Fetch euro-area M3 money supply annual growth. | gauging euro-area monetary conditions and liquidity | fin-research-agent |

### SEC filings (`filings_`, 2 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `filings_recent` | List a US company's recent SEC filings with dates and links. | finding the latest 10-K, 10-Q or 8-K, or a 10-K filing date for credit_fetch_debt_schedule | fin-research-agent |
| `filings_specific_fact` | Fetch the reported history of one financial line item from SEC XBRL data (annual and quarterly). | you need a specific reported figure over time — e.g. 'Revenues', 'NetIncomeLoss', 'LongTermDebt', 'CashAndCashEquivalentsAtCarryingValue' | fin-research-agent |

### Full pipeline runs (`pipeline_`, 2 tools)

| Tool | What it does | Use when | Source |
|---|---|---|---|
| `pipeline_equity_snapshot` | Run the full equity analysis for a US-listed company and return all results as data (no PDF). | you want a complete picture in one call — 5 years of fundamentals, risk and solvency (Altman Z, WACC, debt maturity), valuation, red flags, trend commentary, management guidance and track record | pipeline |
| `pipeline_pdf_brief` | Generate the multi-page PDF equity research brief for a US-listed company. | the user wants a finished, shareable report rather than raw numbers | pipeline |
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

The offline suite (16 tests) checks every calculator against hand-worked values, the vendored maths, that all
67 tools register with descriptions, that every tool is wrapped by the error catcher (bad inputs return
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
