"""Print the README tool catalog (markdown) from the registered tools' docstrings.

Usage: python scripts/gen_catalog.py > catalog.md   (paste between the CATALOG markers in README.md)
"""

import inspect

from financial_toolbox.server import tools_by_domain

TITLES = {
    "credit": "Credit & solvency", "bond": "Bond, rates & credit spreads", "valuation": "Valuation & cost of capital",
    "equity": "Equity fundamentals", "earnings_quality": "Earnings quality", "technical": "Technical analysis",
    "quant": "Quantitative risk & statistics", "macro": "Macro-economic data", "filings": "SEC filings",
    "pipeline": "Full pipeline runs",
}


def field(doc: str, name: str) -> str:
    for line in doc.splitlines():
        if line.startswith(name + ":"):
            return line[len(name) + 1:].strip().rstrip(".")
    return ""


def mark(name: str, doc: str) -> str:
    """🔌 needs the Equity Snapshot Pipeline (and network); 🌐 fetches live data; no mark = pure calculator."""
    src = field(doc, "Source")
    if "EQUITY_PIPELINE_PATH" in src:
        return " 🔌"
    inputs = field(doc, "Inputs")
    live = "fetch" in name or any(w in inputs for w in ("FRED_API_KEY", "SEC", "No key needed"))
    return " 🌐" if live else ""


def cell(text: str) -> str:
    return text.replace("|", "\\|")


for domain, fns in tools_by_domain().items():
    print(f"### {TITLES[domain]} (`{domain}_`, {len(fns)} tools)\n")
    print("| Tool | What it does | Inputs | Logic | Output |\n|---|---|---|---|---|")
    for fn in fns:
        doc = inspect.getdoc(fn)
        what = cell(doc.splitlines()[0].rstrip("."))
        print(f"| `{fn.__name__}`{mark(fn.__name__, doc)} | {what} | {cell(field(doc, 'Inputs'))} | "
              f"{cell(field(doc, 'Logic'))} | {cell(field(doc, 'Returns'))} |")
    print()
