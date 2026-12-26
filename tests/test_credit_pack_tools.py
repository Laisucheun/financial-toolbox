"""Offline tests for the tools ported from the credit-evaluation-pack: DSCR, cash conversion cycle, scorecard."""

import pytest

from financial_toolbox import credit


def test_dscr_formula_and_minimum():
    r = credit.credit_dscr(ebitda=150, interest_paid=-20, principal_due=60, tax_paid=-30)
    assert r["cfads"] == 120 and r["debt_service"] == 80
    assert r["dscr"] == pytest.approx(1.5)
    assert r["meets_minimum"] is True and r["headroom"] == pytest.approx(120 - 1.25 * 80)
    assert credit.credit_dscr(100, 50, 50, min_dscr=1.25)["meets_minimum"] is False
    assert "error" in credit.credit_dscr(100, 0, 0)


def test_cash_conversion_cycle():
    r = credit.credit_cash_conversion_cycle(revenue=365, cost_of_sales=-182.5, receivables=30,
                                            inventory=20, payables=10)
    assert (r["dso_days"], r["dio_days"], r["dpo_days"], r["ccc_days"]) == (30.0, 40.0, 20.0, 50.0)
    assert credit.credit_cash_conversion_cycle(100, 0, 10, 10, 10)["ccc_days"] is None


def test_scorecard_grades_and_bands():
    strong = credit.credit_scorecard({"net_debt_to_ebitda": 0.5, "interest_cover": 10, "dscr": 2.5,
                                      "gearing": 0.2, "current_ratio": 2.5, "ebit_margin": 0.25,
                                      "revenue": 6e9})
    assert strong["grade"] == 1 and strong["weighted_score"] == 5.0 and strong["provisional"] is False
    weak = credit.credit_scorecard({"net_debt_to_ebitda": 6, "interest_cover": 1.2, "dscr": 0.8,
                                    "gearing": 2.5, "current_ratio": 0.8, "ebit_margin": 0.01,
                                    "revenue": 5e7})
    assert weak["grade"] == 7 and weak["recommendation"] == "Decline."
    # boundary: exactly on a cut-off earns that band
    mid = credit.credit_scorecard({"dscr": 1.25})
    assert mid["factors"][2]["score"] == 3 and mid["provisional"] is True


def test_scorecard_special_cases_and_overrides():
    net_cash = credit.credit_scorecard({"net_debt": -10, "finance_costs": 0, "current_ratio": 2.0})
    scores = {f["factor"]: (f["score"], f["note"]) for f in net_cash["factors"]}
    assert scores["net_debt_to_ebitda"] == (5, "net cash") and scores["interest_cover"] == (5, "no finance costs")
    neg_eq = credit.credit_scorecard({"interest_cover": 10, "dscr": 3, "total_equity": -1})
    assert neg_eq["grade"] == 7 and neg_eq["overrides"]
    capped = credit.credit_scorecard({"interest_cover": 10, "dscr": 3, "altman_z_double_prime": 0.9})
    assert capped["grade"] == 5 and "capped" in capped["overrides"][0]
    assert "error" in credit.credit_scorecard({})
    assert "error" in credit.credit_scorecard({"dscr": "abc", "gearing": None})
