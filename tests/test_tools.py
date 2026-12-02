"""Offline tests: pure calculators, the vendored maths, and the MCP wiring."""

import asyncio
import json

import pytest

from financial_toolbox import bond, credit, equity, quant, technical, valuation
from financial_toolbox.server import build_server, tools_by_domain


def test_altman_z_matches_formula_and_zones():
    r = credit.credit_altman_z_score(10, 20, 15, 100, 50, 120, 100)
    assert r["z_score"] == pytest.approx(3.295)
    assert r["zone"] == "Safe"
    assert credit.credit_altman_z_score(-10, -5, 1, 10, 80, 50, 100)["zone"] == "Distress zone"


def test_liquidity_and_leverage():
    liq = credit.credit_liquidity_ratios(200, 100, inventory=50, cash=30, short_term_investments=10)
    assert (liq["current_ratio"], liq["quick_ratio"], liq["cash_ratio"]) == (2.0, 1.5, 0.4)
    lev = credit.credit_leverage_ratios(total_debt=300, equity=100, ebitda=150, cash=0, ebit=60, interest_expense=-20)
    assert lev["debt_to_equity"] == 3.0 and lev["net_debt_to_ebitda"] == 2.0 and lev["interest_coverage"] == 3.0
    assert credit.credit_leverage_ratios(100, equity=-5)["debt_to_equity"] is None


def test_debt_maturity_profile_wam_and_flags():
    r = credit.credit_debt_maturity_profile({"2027": 50, "2028": 10, "2029": 10, "thereafter": 30}, 100, 2026)
    assert r["wam_years"] == pytest.approx((1 * 50 + 2 * 10 + 3 * 10) / 70, abs=0.05)
    assert any("2027: 50%" in f for f in r["maturity_flags"])
    assert any("3-year window" in f for f in r["maturity_flags"])


def test_red_flags_use_pipeline_thresholds():
    r = credit.credit_red_flags({"current_ratio": 0.6, "interest_coverage": 1.54, "altman_z": 1.43,
                                 "de_ratio": 1.38, "de_ratio_prior": 1.22, "period": "FY25"})
    text = " ".join(r["flags"])
    assert r["count"] == 4 and "distress zone" in text and "re-leveraging" in text
    assert credit.credit_red_flags({"current_ratio": 0.9}, {"current_ratio": 0.8})["count"] == 0


def test_cost_of_capital():
    ke = valuation.valuation_capm_cost_of_equity(0.04, 1.2, 0.05)["cost_of_equity"]
    assert ke == pytest.approx(0.10)
    w = valuation.valuation_wacc(800, 200, ke, 0.05, tax_rate=0.9)  # bad tax → 21% fallback
    assert w["tax_rate"] == 0.21
    assert w["wacc"] == pytest.approx(0.8 * 0.10 + 0.2 * 0.05 * 0.79)
    kd = bond.bond_rating_implied_cost_of_debt(0.04, 0.01, 0.25)
    assert kd["after_tax_cost_of_debt"] == pytest.approx(0.0375)


def test_rating_map():
    assert bond.bond_rating_to_oas_series("Baa2")["tier"] == "BBB"
    assert bond.bond_rating_to_oas_series("AAA")["fred_series"] == "BAMLC0A2CAA"
    assert "error" in bond.bond_rating_to_oas_series("ZZZ")


def test_multiples_and_peers():
    m = valuation.valuation_multiples(price=10, diluted_shares=100, net_income=50, book_equity=-1,
                                      total_debt=200, cash=100, ebitda=110, revenue=500)
    assert m["enterprise_value"] == 1100 and m["pe"] == 20 and m["pb"] is None and m["ev_ebitda"] == 10
    p = valuation.valuation_peer_percentile(15, [10, 12, 14, 20])
    assert p["percentile"] == 75.0 and p["peer_median"] == 13


def test_growth_guards():
    g = equity.equity_growth([120, 100, -50, 80])
    assert g["yoy_pct"][0] == pytest.approx(20.0)
    assert g["yoy_pct"][1] is None  # sign change
    assert g["cagr"] == pytest.approx((120 / 80) ** (1 / 3) - 1)
    assert equity.equity_growth([110, 100])["cagr"] is None  # < 3 periods


def test_margins_guards_and_returns():
    m = equity.equity_margins(1000, gross_profit=200, operating_income=200)
    assert m["gross_margin"] is None and "not reported" in m["note"]
    r = equity.equity_returns(net_income=100, total_assets=2000, equity=1000, equity_prior=600,
                              operating_income=300, total_debt=500)
    assert r["roe"] == pytest.approx(0.125) and r["roic_proxy"] == pytest.approx(300 * 0.79 / 1500)
    assert equity.equity_operating_leverage(110, 100, 200, 100)["non_representative"] is False
    assert equity.equity_operating_leverage(101, 100, 130, 100)["non_representative"] is True


def test_dividend_safety_score():
    r = equity.equity_dividend_analysis([60, 55, 50, 45, 40, 35], [100] * 6, [200] * 6, [150] * 6)
    assert r["consecutive_growth_years"] == 5
    assert r["dividend_safety_score"] == 100  # payout 40% (+30), streak ≥5 (+25), CAGR > 5% (+15)
    assert equity.equity_dividend_analysis([0, 0], [1, 1], [1, 1], [1, 1])["dividend_safety_score"] == 30


def test_vendored_quant_and_technical():
    prices = [100 + i + (i % 3) for i in range(60)]
    assert 0 <= technical.technical_rsi(prices)["rsi"] <= 100
    assert technical.technical_sma([1, 2, 3, 4], 2)["sma"] == 3.5
    assert quant.quant_max_drawdown([100, 120, 90, 130])["max_drawdown_pct"] == -25.0
    assert bond.bond_yield_spread(4.5, 4.0)["inverted"] is True


def test_every_tool_is_registered_with_a_description():
    server = build_server()
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    expected = {f.__name__ for fns in tools_by_domain().values() for f in fns}
    assert names == expected and len(names) == len(expected) == 67
    assert all(t.description for t in tools)


def test_mcp_call_and_missing_pipeline_message(monkeypatch):
    monkeypatch.delenv("EQUITY_PIPELINE_PATH", raising=False)
    server = build_server()
    out = asyncio.run(server.call_tool("pipeline_equity_snapshot", {"ticker": "AAPL"}))
    assert "EQUITY_PIPELINE_PATH" in json.loads(out.content[0].text)["error"]


def test_every_tool_catches_errors():
    for fns in tools_by_domain().values():
        for fn in fns:
            assert hasattr(fn, "__wrapped__"), f"{fn.__name__} is not wrapped by guarded"
    bad = credit.credit_debt_maturity_profile({"2027": "x"}, 100, 2026)
    assert bad["tool"] == "credit_debt_maturity_profile" and "TypeError" in bad["error"]
    assert "error" in valuation.valuation_peer_percentile(1.0, [])
    assert "error" in quant.quant_beta([0.01] * 5, [0.02] * 4)


def test_no_duplicate_tools_remain():
    removed = {"filings_insider_form4_list", "filings_company_facts", "earnings_quality_debt_structure",
               "bond_fetch_risk_free_rate", "bond_fetch_oas_spread", "macro_fred_multiple_series",
               "macro_ecb_snapshot", "macro_imf_weo_snapshot", "macro_worldbank_indicator"}
    names = {f.__name__ for fns in tools_by_domain().values() for f in fns}
    assert not names & removed


def test_every_description_is_structured_for_tool_selection():
    import inspect
    for fns in tools_by_domain().values():
        for fn in fns:
            doc = inspect.getdoc(fn)
            for label in ("Use when:", "Logic:", "Inputs:", "Returns:", "Related:", "Source:"):
                assert f"\n{label}" in doc, f"{fn.__name__} missing '{label}'"
            for name in doc.split("Related:")[1].split("\n")[0].replace(";", ",").split(","):
                name = name.strip().split(" ")[0].rstrip(".")
                if "_" in name:
                    assert name in {f.__name__ for v in tools_by_domain().values() for f in v}, f"{fn.__name__} relates to unknown {name}"
