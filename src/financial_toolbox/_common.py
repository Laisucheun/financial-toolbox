"""Shared helpers: safe maths, JSON conversion, and lazy access to the Equity Snapshot Pipeline."""

from __future__ import annotations

import datetime
import math
import os
import sys
from typing import Any


def safe_div(a: float | None, b: float | None) -> float | None:
    """a / b, or None when either side is missing or b is zero."""
    if a is None or b is None or b == 0:
        return None
    return a / b


def num(x: Any) -> float | None:
    """Return x as a float when it is a finite number, else None."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x) if math.isfinite(x) else None


def jsonable(obj: Any) -> Any:
    """Convert numpy / pandas / datetime objects into plain JSON-safe Python values."""
    try:
        import numpy as np
        import pandas as pd
    except ImportError:  # pragma: no cover
        np = pd = None
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [jsonable(v) for v in obj]
    if pd is not None and isinstance(obj, pd.DataFrame):
        return jsonable(obj.reset_index().to_dict(orient="records"))
    if pd is not None and isinstance(obj, pd.Series):
        return jsonable(obj.to_dict())
    if np is not None and isinstance(obj, np.ndarray):
        return jsonable(obj.tolist())
    if np is not None and isinstance(obj, np.generic):
        return jsonable(obj.item())
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    if isinstance(obj, (str, int, bool)) or obj is None:
        return obj
    return str(obj)


# ── Equity Snapshot Pipeline (github.com/Laisucheun/Equity_Snapshot_Pipeline) ──

class PipelineUnavailable(RuntimeError):
    pass


def pipeline_root() -> str:
    """Path to a local clone of the Equity Snapshot Pipeline (env EQUITY_PIPELINE_PATH)."""
    root = os.environ.get("EQUITY_PIPELINE_PATH", "")
    if not root or not os.path.isdir(root):
        raise PipelineUnavailable(
            "Set EQUITY_PIPELINE_PATH to a local clone of "
            "https://github.com/Laisucheun/Equity_Snapshot_Pipeline (with its requirements installed)."
        )
    if root not in sys.path:
        sys.path.insert(0, root)
    return root


def edgar_identity() -> str:
    """SEC EDGAR identity ('Name email'), from env SEC_IDENTITY (or SEC_USER_AGENT)."""
    return (os.environ.get("SEC_IDENTITY") or os.environ.get("SEC_USER_AGENT")
            or "FinancialToolbox research@example.com")


def guarded(fn):
    """Catch every exception (and empty results) and return {'error': ..., 'tool': ...} instead of raising,
    so an MCP client always gets a readable JSON answer."""
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            result = fn(*args, **kwargs)
            if result in ({}, None):
                return {"error": "no data returned (check the ticker, API keys and network access)", "tool": fn.__name__}
            return jsonable(result)
        except PipelineUnavailable as e:
            return {"error": str(e), "tool": fn.__name__}
        except Exception as e:  # noqa: BLE001 — surfaced to the caller
            return {"error": f"{type(e).__name__}: {e}", "tool": fn.__name__}
    return wrapper
