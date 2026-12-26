"""Credit & solvency tools.

Formulas mirror the Equity Snapshot Pipeline's RiskAgent (core/agents.py) so results
match the PDF briefs. Pure tools take numbers; `credit_fetch_*` tools fetch data.
"""

from __future__ import annotations

from ._common import edgar_identity, guarded, num, pipeline_root, safe_div

# Default red-flag thresholds from the pipeline's pipeline_config.csv / _CONFIG_DEFAULTS.
DEFAULT_THRESHOLDS = {
    "current_ratio": 1.0,          # below → liquidity flag
    "de_ratio": 3.0,               # above → high leverage flag
    "interest_coverage": 2.0,      # below → debt service flag
    "gross_margin_drop_bps": 500,  # YoY drop above → margin compression flag
    "revenue_cagr_negative": 0.0,  # below → contraction flag
    "net_margin_negative": 0.0,    # below → net loss flag
    "op_leverage_distortion": 15.0,
    "ev_ebitda_premium": 30.0,
    "pe_current_premium": 45.0,
}


@guarded
def credit_altman_z_score(working_capital: float, retained_earnings: float, ebit: float,
                          market_value_equity: float, total_liabilities: float,
                          revenue: float, total_assets: float) -> dict:
    """Compute the Altman Z-score, a bankruptcy-risk score for a non-financial company, and its zone.
    Use when: judging a company's distress / default risk from its balance sheet and income statement.
    Logic: Z = 1.2·(WC/TA) + 1.4·(RE/TA) + 3.3·(EBIT/TA) + 0.6·(MVE/TL) + 1.0·(Sales/TA); zone: Z > 2.99 Safe, > 1.81 Grey, else Distress. Errors if TA or TL ≤ 0.
    Inputs: working capital, retained earnings, EBIT, market value of equity, total liabilities, revenue, total assets — all in the same currency unit. Not valid for banks, insurers, E&P producers or regulated utilities.
    Returns: z_score, zone (Safe > 2.99, Grey zone 1.81–2.99, Distress zone < 1.81), the five weighted components. It is a score, not a probability.
    Related: credit_red_flags, credit_liquidity_ratios, credit_leverage_ratios.
    Source: pipeline logic (standalone)."""
    if not total_assets or total_assets <= 0 or not total_liabilities or total_liabilities <= 0:
        return {"error": "total_assets and total_liabilities must be positive"}
    x = {
        "x1_working_capital_to_assets": working_capital / total_assets,
        "x2_retained_earnings_to_assets": retained_earnings / total_assets,
        "x3_ebit_to_assets": ebit / total_assets,
        "x4_market_equity_to_liabilities": market_value_equity / total_liabilities,
        "x5_sales_to_assets": revenue / total_assets,
    }
    z = (1.2 * x["x1_working_capital_to_assets"] + 1.4 * x["x2_retained_earnings_to_assets"]
         + 3.3 * x["x3_ebit_to_assets"] + 0.6 * x["x4_market_equity_to_liabilities"]
         + 1.0 * x["x5_sales_to_assets"])
    zone = "Safe" if z > 2.99 else ("Grey zone" if z > 1.81 else "Distress zone")
    return {"z_score": round(z, 4), "zone": zone, "components": {k: round(v, 4) for k, v in x.items()}}


@guarded
def credit_liquidity_ratios(current_assets: float, current_liabilities: float,
                            inventory: float = 0.0, cash: float | None = None,
                            short_term_investments: float = 0.0) -> dict:
    """Compute short-term liquidity: current ratio, quick ratio, cash ratio and working capital.
    Use when: checking whether a company can meet obligations due within a year.
    Logic: Current = CA/CL; Quick = (CA − Inventory)/CL; Cash = (Cash + ST investments)/CL (only if cash given); Working capital = CA − CL.
    Inputs: current assets, current liabilities; optional inventory, cash and short-term investments (same currency unit).
    Returns: current_ratio, quick_ratio ((CA − inventory) / CL), cash_ratio ((cash + ST investments) / CL), working_capital.
    Related: credit_leverage_ratios, credit_red_flags, credit_altman_z_score.
    Source: pipeline logic (standalone)."""
    cr = safe_div(current_assets, current_liabilities)
    qr = safe_div(current_assets - (inventory or 0.0), current_liabilities)
    cash_r = safe_div((cash or 0.0) + (short_term_investments or 0.0), current_liabilities) if cash is not None else None
    return {"current_ratio": cr, "quick_ratio": qr, "cash_ratio": cash_r,
            "working_capital": current_assets - current_liabilities}


@guarded
def credit_leverage_ratios(total_debt: float, equity: float | None = None, ebitda: float | None = None,
                           cash: float = 0.0, ebit: float | None = None,
                           interest_expense: float | None = None) -> dict:
    """Compute leverage and debt-service ratios: D/E, debt-to-capital, net debt/EBITDA and interest coverage.
    Use when: assessing how indebted a company is and whether earnings cover interest.
    Logic: Net debt = Debt − Cash; D/E = Debt/Equity (equity > 0); Debt/Capital = Debt/(Debt + Equity); Net debt/EBITDA (EBITDA > 0); Coverage = EBIT/|Interest|.
    Inputs: total debt; optional equity, EBITDA, cash, EBIT, interest expense (sign ignored). Same currency unit.
    Returns: debt_to_equity (None if equity ≤ 0), debt_to_capital, net_debt, net_debt_to_ebitda, interest_coverage (EBIT / interest).
    Related: credit_liquidity_ratios, credit_red_flags, credit_fetch_debt_schedule.
    Source: pipeline logic (standalone)."""
    net_debt = total_debt - (cash or 0.0)
    return {
        "debt_to_equity": safe_div(total_debt, equity) if equity and equity > 0 else None,
        "debt_to_capital": safe_div(total_debt, total_debt + equity) if equity is not None else None,
        "net_debt": net_debt,
        "net_debt_to_ebitda": safe_div(net_debt, ebitda) if ebitda and ebitda > 0 else None,
        "interest_coverage": safe_div(ebit, abs(interest_expense)) if (ebit is not None and interest_expense) else None,
    }


@guarded
def credit_is_derived_cost_of_debt(interest_expense: float, debt_begin: float, debt_end: float) -> dict:
    """Estimate a company's blended cost of debt from its own financials: interest expense / average total debt.
    Use when: no credit rating is available, or to cross-check a rating-implied cost of debt.
    Logic: Average debt = (Debt_begin + Debt_end)/2; Kd = |Interest expense| / Average debt.
    Inputs: annual interest expense, total debt at the start and end of the year (same unit).
    Returns: cost_of_debt (decimal), average_debt.
    Related: bond_rating_implied_cost_of_debt, valuation_wacc.
    Source: pipeline logic (standalone)."""
    avg = (debt_begin + debt_end) / 2
    return {"cost_of_debt": safe_div(abs(interest_expense), avg), "average_debt": avg}


@guarded
def credit_debt_maturity_profile(maturities: dict[str, float], total_debt: float, filing_year: int) -> dict:
    """Analyse a debt maturity schedule: maturity wall, weighted-average maturity (WAM) and refinancing-risk flags.
    Use when: checking refinancing risk — whether a lot of debt falls due in one year or a short window.
    Logic: Sort buckets by year; % = amount / max(total debt, Σ buckets); WAM = Σ(years from filing × amount)/Σ amount for buckets 1–30 yrs out; flag any year ≥ 25% and the first rolling 3-year window ≥ 45% ('thereafter' excluded).
    Inputs: maturities as {year label: amount}, e.g. {"2027": 500, "2028": 300, "thereafter": 1200}; total debt; the filing year (WAM is measured from it).
    Returns: maturity_wall (amount and % per year), wam_years, maturity_flags (any year ≥ 25% of debt; any 3-year window ≥ 45%).
    Related: credit_fetch_debt_schedule (gets the schedule), credit_fetch_debt_note.
    Source: pipeline logic (standalone)."""
    def year_of(label: str) -> int:
        try:
            return int(str(label)[:4])
        except ValueError:
            return 9999

    items = sorted(maturities.items(), key=lambda kv: year_of(kv[0]))
    denom = max(total_debt or 0.0, sum(v for _, v in items))
    if denom <= 0:
        return {"error": "no debt to profile"}
    wall, wam_num, wam_den = {}, 0.0, 0.0
    for label, amt in items:
        wall[label] = {"amount": amt, "pct": round(amt / denom * 100, 1)}
        offset = year_of(label) - filing_year
        if 0 < offset <= 30:
            wam_num += offset * amt
            wam_den += amt
    flags = [f"{y}: {d['pct']:.0f}% of debt maturing" for y, d in wall.items()
             if d["pct"] >= 25 and "thereafter" not in str(y).lower()]
    years = [y for y in wall if "thereafter" not in str(y).lower()]
    for i in range(len(years) - 2):
        window = sum(wall[years[j]]["pct"] for j in range(i, i + 3))
        if window >= 45:
            flags.append(f"{years[i]}–{years[i + 2]}: {window:.0f}% of debt in 3-year window")
            break
    return {"maturity_wall": wall, "wam_years": round(wam_num / wam_den, 1) if wam_den else None,
            "maturity_flags": flags}


@guarded
def credit_red_flags(metrics: dict, thresholds: dict | None = None) -> dict:
    """Screen a company's metrics against red-flag thresholds and explain each breach in plain language.
    Use when: summarising what looks risky after computing ratios (liquidity, leverage, coverage, distress, margins, growth, valuation).
    Logic: Compares each supplied metric with its threshold (defaults merged with overrides): CR < 1.0, D/E > 3.0 or rising vs prior, coverage < 2.0, Altman Z < 1.81 (distress) / ≤ 2.99 (grey), GM drop > 500bps, revenue CAGR < 0, net margin < 0, |op leverage| > 15, EV/EBITDA > 30, P/E > 45; writes one sentence per breach.
    Inputs: metrics dict with any of current_ratio, de_ratio, de_ratio_prior, interest_coverage, altman_z, gross_margin, gross_margin_prior, revenue_cagr, net_margin (decimals), operating_leverage, ev_ebitda, pe_current, period (e.g. 'FY25'); optional thresholds to override the defaults (current ratio 1.0x, D/E 3.0x, coverage 2.0x, gross-margin drop 500bps, EV/EBITDA 30x, P/E 45x, operating leverage 15x).
    Returns: flags (list of sentences with value, threshold and consequence), count, thresholds_used.
    Related: credit_altman_z_score, credit_liquidity_ratios, credit_leverage_ratios, equity_margins.
    Source: pipeline logic (standalone)."""
    t = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    m, p, flags = metrics, metrics.get("period", "latest"), []

    def v(k):
        return num(m.get(k))

    if v("current_ratio") is not None and v("current_ratio") < t["current_ratio"]:
        flags.append(f"Current ratio {v('current_ratio'):.2f}x ({p}) below {t['current_ratio']:.1f}x threshold — current liabilities exceed current assets")
    if v("de_ratio") is not None and v("de_ratio") > t["de_ratio"]:
        flags.append(f"D/E ratio {v('de_ratio'):.2f}x ({p}) above {t['de_ratio']:.1f}x threshold — high leverage")
    if v("de_ratio") is not None and v("de_ratio_prior") is not None and v("de_ratio") > v("de_ratio_prior"):
        flags.append(f"D/E ratio increasing: {v('de_ratio'):.2f}x ({p}) vs {v('de_ratio_prior'):.2f}x prior — re-leveraging trend")
    if v("interest_coverage") is not None and v("interest_coverage") < t["interest_coverage"]:
        flags.append(f"Interest coverage {v('interest_coverage'):.2f}x ({p}) below {t['interest_coverage']:.1f}x threshold — EBIT barely covers debt service")
    if v("altman_z") is not None:
        z = v("altman_z")
        if z < 1.81:
            flags.append(f"Altman Z-Score {z:.2f} ({p}) in distress zone (below 1.81) — elevated default risk")
        elif z <= 2.99:
            flags.append(f"Altman Z-Score {z:.2f} ({p}) in grey zone (1.81–2.99) — monitor solvency")
    if v("gross_margin") is not None and v("gross_margin_prior") is not None:
        drop_bps = (v("gross_margin_prior") - v("gross_margin")) * 10000
        if drop_bps > t["gross_margin_drop_bps"]:
            flags.append(f"Gross margin down {drop_bps:.0f}bps YoY ({p}) above {t['gross_margin_drop_bps']:.0f}bps threshold — margin compression")
    if v("revenue_cagr") is not None and v("revenue_cagr") < t["revenue_cagr_negative"]:
        flags.append(f"Revenue CAGR {v('revenue_cagr') * 100:.1f}% below {t['revenue_cagr_negative']:.0%} — top-line contraction")
    if v("net_margin") is not None and v("net_margin") < t["net_margin_negative"]:
        flags.append(f"Net margin {v('net_margin') * 100:.1f}% ({p}) negative — net loss")
    if v("operating_leverage") is not None and abs(v("operating_leverage")) > t["op_leverage_distortion"]:
        flags.append(f"Operating leverage non-representative: {v('operating_leverage'):.2f}x — operating margin swung on a low base")
    if v("ev_ebitda") is not None and v("ev_ebitda") > t["ev_ebitda_premium"]:
        flags.append(f"EV/EBITDA {v('ev_ebitda'):.1f}x above {t['ev_ebitda_premium']:.0f}x — premium valuation")
    if v("pe_current") is not None and v("pe_current") > t["pe_current_premium"]:
        flags.append(f"P/E {v('pe_current'):.1f}x above {t['pe_current_premium']:.0f}x — premium valuation")
    return {"flags": flags, "count": len(flags), "thresholds_used": t}


@guarded
def credit_dscr(ebitda: float, interest_paid: float, principal_due: float, tax_paid: float = 0.0,
                min_dscr: float = 1.25) -> dict:
    """Compute the DSCR (Debt Service Coverage Ratio): how many times a year's cash flow covers interest plus principal due.
    Use when: sizing or reviewing a loan and asking whether the borrower's cash flow can pay its debt service.
    Logic: CFADS (cash flow available for debt service) = EBITDA − |tax paid|; debt service = |interest paid| + |principal due in the year|; DSCR = CFADS / debt service; meets_minimum when DSCR ≥ min_dscr (default 1.25x, a common lender floor). Errors if debt service is zero.
    Inputs: EBITDA, interest paid, principal due within the year, optional tax paid (signs ignored for costs), optional min_dscr. Same currency unit, same 12-month period.
    Returns: dscr, cfads, debt_service, min_dscr, meets_minimum, headroom (CFADS − min_dscr × debt service; negative means a shortfall).
    Related: credit_leverage_ratios, credit_scorecard, credit_debt_maturity_profile.
    Source: credit-evaluation-pack logic (standalone)."""
    debt_service = abs(interest_paid) + abs(principal_due)
    if debt_service == 0:
        return {"error": "interest_paid and principal_due are both zero, so there is no debt service to cover"}
    cfads = ebitda - abs(tax_paid or 0.0)
    dscr = cfads / debt_service
    return {"dscr": round(dscr, 4), "cfads": cfads, "debt_service": debt_service, "min_dscr": min_dscr,
            "meets_minimum": dscr >= min_dscr, "headroom": cfads - min_dscr * debt_service}


@guarded
def credit_cash_conversion_cycle(revenue: float, cost_of_sales: float, receivables: float,
                                 inventory: float, payables: float, days_in_period: int = 365) -> dict:
    """Compute the cash conversion cycle: days to collect from customers plus days stock sits, minus days taken to pay suppliers.
    Use when: judging working-capital needs, how much a borrower's growth ties up in cash, or why profit isn't turning into cash.
    Logic: DSO (days sales outstanding) = receivables / revenue × days; DIO (days inventory outstanding) = inventory / |cost of sales| × days; DPO (days payables outstanding) = payables / |cost of sales| × days; CCC = DSO + DIO − DPO. Use average balances where available.
    Inputs: revenue and cost of sales for the period (cost sign ignored), trade receivables, inventory and trade payables (period-end or average), optional days_in_period (365 for a year, 90 for a quarter).
    Returns: dso_days, dio_days, dpo_days, ccc_days (None for any part whose denominator is zero).
    Related: credit_liquidity_ratios, equity_efficiency, credit_scorecard.
    Source: credit-evaluation-pack logic (standalone)."""
    cogs = abs(cost_of_sales) if cost_of_sales is not None else None
    dso = safe_div(receivables * days_in_period, revenue)
    dio = safe_div(inventory * days_in_period, cogs)
    dpo = safe_div(payables * days_in_period, cogs)
    ccc = dso + dio - dpo if None not in (dso, dio, dpo) else None
    r = lambda x: None if x is None else round(x, 1)  # noqa: E731
    return {"dso_days": r(dso), "dio_days": r(dio), "dpo_days": r(dpo), "ccc_days": r(ccc)}


# Credit scorecard: (key, label, weight, higher_is_better, cut-offs for scores 5, 4, 3, 2).
# Illustrative lender rules of thumb, not calibrated on default data.
SCORECARD_FACTORS = [
    ("net_debt_to_ebitda", "Net debt / EBITDA", 0.25, False, (1.0, 2.0, 3.0, 4.5)),
    ("interest_cover", "Interest cover (EBIT / finance costs)", 0.20, True, (8.0, 4.0, 2.5, 1.5)),
    ("dscr", "DSCR (Debt Service Coverage Ratio)", 0.20, True, (2.0, 1.5, 1.25, 1.0)),
    ("gearing", "Gearing (debt / equity)", 0.10, False, (0.3, 0.6, 1.0, 2.0)),
    ("current_ratio", "Current ratio", 0.10, True, (2.0, 1.5, 1.2, 1.0)),
    ("ebit_margin", "EBIT margin", 0.10, True, (0.20, 0.12, 0.07, 0.03)),
    ("revenue", "Scale (revenue)", 0.05, True, (5e9, 1e9, 5e8, 1e8)),
]
SCORECARD_GRADES = [(4.5, 1, "Strong"), (4.0, 2, "Good"), (3.5, 3, "Satisfactory"), (3.0, 4, "Adequate"),
                    (2.5, 5, "Watch"), (2.0, 6, "Weak"), (0.0, 7, "High risk")]
SCORECARD_RECOMMENDATION = {
    1: "Acceptable on standard terms.", 2: "Acceptable on standard terms.",
    3: "Acceptable; monitor leverage and coverage annually.",
    4: "Acceptable with covenants (leverage and DSCR floors).",
    5: "Refer to credit committee; consider security and tighter covenants.",
    6: "Decline unless strong security or a guarantor is available.", 7: "Decline.",
}


@guarded
def credit_scorecard(metrics: dict) -> dict:
    """Grade a borrower on a 7-factor credit scorecard and map it to an internal rating from 1 (Strong) to 7 (High risk).
    Use when: turning a set of credit ratios into one rating and a lending recommendation, e.g. for a credit paper.
    Logic: Each factor scores 5 (strong) to 1 (weak) against fixed cut-offs — net debt/EBITDA ≤1.0/2.0/3.0/4.5x (25%), interest cover ≥8/4/2.5/1.5x (20%), DSCR ≥2.0/1.5/1.25/1.0x (20%), gearing ≤0.3/0.6/1.0/2.0x (10%), current ratio ≥2.0/1.5/1.2/1.0x (10%), EBIT margin ≥20/12/7/3% (10%), revenue ≥5bn/1bn/500m/100m (5%). Net cash scores 5; no finance costs scores 5 on cover; negative equity scores 1 on gearing. Missing factors drop out and the rest are re-weighted; over 30% of weight missing marks the grade provisional. Weighted score ≥4.5 → 1, ≥4.0 → 2, ≥3.5 → 3, ≥3.0 → 4, ≥2.5 → 5, ≥2.0 → 6, else 7. Overrides: negative equity → 7; Altman Z'' below 1.10 caps the grade at 5. Cut-offs are illustrative, not calibrated on default data.
    Inputs: metrics dict with any of net_debt_to_ebitda, interest_cover, dscr, gearing, current_ratio, ebit_margin (decimal), revenue (in the currency unit, scale cut-offs assume RM or similar); optional net_debt, ebitda, finance_costs, total_equity and altman_z_double_prime for the special cases and overrides.
    Returns: grade, grade_label, weighted_score, provisional, recommendation, overrides, factors (value, score, weight, note per factor).
    Related: credit_dscr, credit_leverage_ratios, credit_liquidity_ratios, credit_red_flags.
    Source: credit-evaluation-pack logic (standalone)."""
    m = {k: num(v) for k, v in metrics.items()}
    factors, total_w, missing_w, acc = [], 0.0, 0.0, 0.0
    for key, label, weight, higher, cuts in SCORECARD_FACTORS:
        value, score, note = m.get(key), None, ""
        if value is None:
            if key == "net_debt_to_ebitda" and m.get("net_debt") is not None and m["net_debt"] <= 0:
                score, note = 5, "net cash"
            elif key == "net_debt_to_ebitda" and m.get("ebitda") is not None and m["ebitda"] <= 0:
                score, note = 1, "EBITDA zero or negative with net debt"
            elif key == "interest_cover" and m.get("finance_costs") == 0:
                score, note = 5, "no finance costs"
            elif key == "gearing" and m.get("total_equity") is not None and m["total_equity"] <= 0:
                score, note = 1, "negative equity"
            else:
                note = "data missing"
        else:
            score = next((s for s, cut in zip((5, 4, 3, 2), cuts)
                          if (value >= cut if higher else value <= cut)), 1)
        factors.append({"factor": key, "label": label, "weight": weight, "value": value, "score": score, "note": note})
        if score is None:
            missing_w += weight
        else:
            total_w += weight
            acc += weight * score
    if not total_w:
        return {"error": "none of the scorecard factors were supplied"}
    weighted = acc / total_w
    grade, label = next((g, lbl) for cut, g, lbl in SCORECARD_GRADES if weighted >= cut)
    overrides = []
    if m.get("total_equity") is not None and m["total_equity"] <= 0:
        grade, label = 7, "High risk"
        overrides.append("Negative equity: grade set to 7.")
    elif m.get("altman_z_double_prime") is not None and m["altman_z_double_prime"] < 1.10 and grade < 5:
        grade, label = 5, "Watch"
        overrides.append("Altman Z'' in distress zone (below 1.10): grade capped at 5.")
    return {"grade": grade, "grade_label": label, "weighted_score": round(weighted, 3),
            "provisional": missing_w > 0.30, "recommendation": SCORECARD_RECOMMENDATION[grade],
            "overrides": overrides, "factors": factors}


@guarded
def credit_fetch_debt_schedule(ticker: str, filing_date: str) -> dict:
    """Fetch a US-listed company's debt data from SEC XBRL: total, current and non-current debt, maturity schedule and interest expense.
    Use when: you need real debt figures or a maturity schedule for a US filer.
    Logic: SEC XBRL companyfacts for the 10-K at filing_date; tag waterfall: debt LongTermDebt → lease obligations → NotesPayable; maturities Y1–Y5 + thereafter; interest InterestExpense → InterestExpenseDebt → InterestPaidNet. Values in USD millions.
    Inputs: ticker; filing_date of the 10-K as 'YYYY-MM-DD' (find it with filings_recent).
    Returns: total_debt_m, current_debt_m, noncurrent_debt_m, maturities {year: millions}, interest_expense_m, source.
    Related: credit_debt_maturity_profile (analyse the schedule), credit_fetch_debt_note, credit_leverage_ratios.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from ingestion import xbrl_debt_fetcher as x
    x.set_identity(edgar_identity())
    return x.fetch_xbrl_debt(ticker.upper(), filing_date) or {"error": "no XBRL debt data"}


@guarded
def credit_fetch_debt_note(ticker: str) -> dict:
    """Parse the debt note of a company's latest 10-K into individual borrowings.
    Use when: you need tranche-level detail (coupon, maturity, size) or a weighted-average interest rate.
    Logic: edgartools finds the debt note in the latest 10-K by title; regexes for 7 note layouts extract tranches (name, stated / effective rate) and the maturity table; totals debt, weights the effective rate by size, picks the nearest maturity.
    Inputs: ticker (US SEC filer).
    Returns: tranches, maturities, total_debt_m, wtd_avg_rate, nearest_maturity, source.
    Related: credit_fetch_debt_schedule, credit_debt_maturity_profile.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from ingestion.debt_note_fetcher import fetch_debt_note
    return fetch_debt_note(ticker.upper(), identity=edgar_identity()) or {"error": "no debt note parsed"}


@guarded
def credit_rating_lookup(ticker: str) -> dict:
    """Look up a company's credit ratings (S&P, Moody's, Fitch) and outlook.
    Use when: you need a rating to pick a credit spread or describe credit quality.
    Logic: Looks the ticker up in the pipeline's ratings.csv (manually maintained); returns None/'N/A' fields and logs a warning when missing.
    Inputs: ticker. Reads the pipeline's manually maintained ratings.csv, so ratings can be stale — check as_of_date.
    Returns: sp_rating, moodys_rating, fitch_rating, outlook, as_of_date (None / 'N/A' when not listed).
    Related: bond_rating_to_oas_series, bond_rating_implied_cost_of_debt.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from core.config import get_rating
    return get_rating(ticker)
