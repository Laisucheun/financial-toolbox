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


def summary(fn) -> tuple[str, str, str]:
    doc = inspect.getdoc(fn)
    what = doc.splitlines()[0].replace("|", "/")
    use = field(doc, "Use when").replace("|", "/")
    source = field(doc, "Source").replace(" (needs EQUITY_PIPELINE_PATH)", "")
    return what, use, source


for domain, fns in tools_by_domain().items():
    print(f"### {TITLES[domain]} (`{domain}_`, {len(fns)} tools)\n")
    print("| Tool | What it does | Use when | Source |\n|---|---|---|---|")
    for fn in fns:
        what, use, src = summary(fn)
        print(f"| `{fn.__name__}` | {what} | {use} | {src} |")
    print()
