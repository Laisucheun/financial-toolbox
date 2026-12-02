"""Whole-pipeline tools: run the Equity Snapshot Pipeline end to end for a ticker."""

from __future__ import annotations

import os

from ._common import edgar_identity, guarded, pipeline_root


def _orchestrator():
    pipeline_root()
    from core.orchestrator import EquityAnalystOrchestrator
    return EquityAnalystOrchestrator(edgar_identity=edgar_identity())


@guarded
def pipeline_equity_snapshot(ticker: str, sector: str | None = None) -> dict:
    """Run the full equity analysis for a US-listed company and return all results as data (no PDF).
    Use when: you want a complete picture in one call — 5 years of fundamentals, risk and solvency (Altman Z, WACC, debt maturity), valuation, red flags, trend commentary, management guidance and track record.
    Logic: EquityAnalystOrchestrator.run_data_only: loads up to 5 years of SEC XBRL financials, then runs the Fundamental, Risk, Valuation, Trend-commentary and Guidance agents (the same formulas as the credit_ / equity_ / valuation_ tools) and returns their outputs.
    Inputs: ticker; optional sector (auto-detected from the SEC industry code when omitted). Slow: tens of seconds.
    Returns: ticker, sector, market_cap, periods, fundamental, risk, valuation, commentary, guidance, track_analysis, execution_quality, communication_quality, management_quality.
    Related: pipeline_pdf_brief; individual credit_ / equity_ / valuation_ tools for single metrics.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    return _orchestrator().run_data_only(ticker.upper(), sector=sector)


@guarded
def pipeline_pdf_brief(ticker: str, sector: str | None = None, author: str = "Research Team",
                       output_dir: str | None = None) -> dict:
    """Generate the multi-page PDF equity research brief for a US-listed company.
    Use when: the user wants a finished, shareable report rather than raw numbers.
    Logic: EquityAnalystOrchestrator.run: the same steps as pipeline_equity_snapshot, then renders the multi-page PDF with ReportLab into output_dir.
    Inputs: ticker; optional sector, author (printed on the report), output_dir (default ~/EquityReports). Slow.
    Returns: pdf_path.
    Related: pipeline_equity_snapshot.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    out = output_dir or os.path.join(os.path.expanduser("~"), "EquityReports")
    path = _orchestrator().run(ticker.upper(), sector=sector, author=author, output_dir=out)
    return {"pdf_path": path}
