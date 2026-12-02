"""SEC EDGAR filing tools (from fin-research-agent's sec_filings.py, MIT). No API key needed;
set SEC_IDENTITY ('Your Name you@email.com') as SEC asks for a contact in the User-Agent."""

from __future__ import annotations

from ._common import guarded
from ._vendor.fin_research_agent import sec_filings as sec


@guarded
def filings_recent(ticker: str, form_types: list[str] | None = None) -> dict:
    """List a US company's recent SEC filings with dates and links.
    Use when: finding the latest 10-K, 10-Q or 8-K, or a 10-K filing date for credit_fetch_debt_schedule.
    Logic: Ticker → CIK via sec.gov company_tickers.json; reads the data.sec.gov submissions feed, filters by form type with a per-form cap, and builds the primary-document and EDGAR viewer links.
    Inputs: ticker; optional form_types filter, e.g. ['10-K', '8-K']. Set SEC_IDENTITY ('Name email').
    Returns: filings [{form, date, accession_number, url}].
    Related: filings_specific_fact, credit_fetch_debt_schedule.
    Source: fin-research-agent."""
    return sec.get_recent_filings(ticker, form_types)




@guarded
def filings_specific_fact(ticker: str, concept: str, taxonomy: str = "us-gaap") -> dict:
    """Fetch the reported history of one financial line item from SEC XBRL data (annual and quarterly).
    Use when: you need a specific reported figure over time — e.g. 'Revenues', 'NetIncomeLoss', 'LongTermDebt', 'CashAndCashEquivalentsAtCarryingValue'.
    Logic: Ticker → CIK; data.sec.gov companyconcept/{taxonomy}/{concept}; returns every reported value with period end, form and filing date.
    Inputs: ticker; concept (XBRL tag name); taxonomy (default 'us-gaap'; 'ifrs-full' for IFRS filers). Set SEC_IDENTITY.
    Returns: values [{end_date, value, form (10-K / 10-Q), filed}], newest first, up to 16 periods.
    Related: filings_recent, pipeline_equity_snapshot.
    Source: fin-research-agent."""
    return sec.get_specific_fact(ticker, concept, taxonomy)

