"""MCP server entry point: registers every tool, grouped by domain."""

from __future__ import annotations

import inspect

from . import (bond, credit, earnings_quality, equity, filings, macro, pipeline, quant,
               technical, valuation)

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # MCP Python SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server

# Domain → module. A tool is any public function whose name starts with the domain prefix.
DOMAINS = {
    "credit": credit,
    "bond": bond,
    "valuation": valuation,
    "equity": equity,
    "earnings_quality": earnings_quality,
    "technical": technical,
    "quant": quant,
    "macro": macro,
    "filings": filings,
    "pipeline": pipeline,
}


def tools_by_domain() -> dict[str, list]:
    out = {}
    for prefix, module in DOMAINS.items():
        fns = [f for name, f in inspect.getmembers(module, inspect.isfunction)
               if name.startswith(prefix + "_") and f.__module__ == module.__name__]
        out[prefix] = sorted(fns, key=lambda f: inspect.unwrap(f).__code__.co_firstlineno)
    return out


def build_server() -> _Server:
    server = _Server(
        "financial-toolbox",
        instructions=(
            "Financial-analysis tools grouped by domain prefix: credit_, bond_, valuation_, equity_, "
            "earnings_quality_, technical_, quant_, macro_, filings_, pipeline_. Pure calculators take "
            "numbers; *_fetch_*, macro_, filings_ and pipeline_ tools fetch live data. Ratios are "
            "decimals unless a field name ends in _pct. Series for equity_ tools are newest first; "
            "price series for technical_ and quant_ tools are oldest first. Every tool description has the "
            "same sections — Use when, Inputs, Returns, Related, Source — read them to pick the right tool."
        ),
    )
    for fns in tools_by_domain().values():
        for fn in fns:
            server.add_tool(fn, name=fn.__name__, description=inspect.getdoc(fn))
    return server


def main() -> None:
    build_server().run()


if __name__ == "__main__":
    main()
