"""Technical-analysis tools.

Indicator maths comes from fin-research-agent's quant_tools.py (MIT); price context and
momentum-vs-peers wrap the Equity Snapshot Pipeline's market loaders.
Price lists are ordered **oldest first** (chronological).
"""

from __future__ import annotations

from ._common import guarded, pipeline_root
from ._vendor.fin_research_agent import quant_tools as q


@guarded
def technical_rsi(prices: list[float], period: int = 14) -> dict:
    """Compute the Relative Strength Index (RSI), a 0–100 momentum oscillator.
    Use when: checking whether a stock looks overbought (> 70) or oversold (< 30).
    Logic: Daily changes split into gains and losses; avg gain and avg loss = simple mean of the last `period` changes; RSI = 100 − 100/(1 + avg gain/avg loss); 100 if no losses. None if fewer than period + 1 prices.
    Inputs: closing prices ordered oldest first; period (default 14). Uses simple averages of gains / losses, not Wilder smoothing.
    Returns: rsi, period.
    Related: technical_macd, technical_bollinger_bands.
    Source: fin-research-agent."""
    return {"rsi": q.compute_rsi(prices, period), "period": period}


@guarded
def technical_sma(prices: list[float], period: int) -> dict:
    """Compute a simple moving average of the most recent prices.
    Use when: identifying trend direction or support / resistance (e.g. 50- or 200-day average).
    Logic: Mean of the last `period` prices; None if too few.
    Inputs: prices ordered oldest first; period.
    Returns: sma, period.
    Related: technical_ema, technical_fetch_price_context.
    Source: fin-research-agent."""
    return {"sma": q.compute_sma(prices, period), "period": period}


@guarded
def technical_ema(prices: list[float], period: int) -> dict:
    """Compute an exponential moving average, which weights recent prices more heavily.
    Use when: you want a trend line that reacts faster than a simple moving average.
    Logic: Seed with the SMA of the first `period` prices, then EMA = (price − EMA) × 2/(period + 1) + EMA through the rest.
    Inputs: prices ordered oldest first; period.
    Returns: ema, period.
    Related: technical_sma, technical_macd.
    Source: fin-research-agent."""
    return {"ema": q.compute_ema(prices, period), "period": period}


@guarded
def technical_macd(prices: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> dict:
    """Compute MACD (moving average convergence divergence): MACD line, signal line, histogram and crossover.
    Use when: spotting trend changes and momentum shifts.
    Logic: MACD line = EMA(fast) − EMA(slow); signal = EMA(signal) of the MACD line; histogram = MACD − signal; crossover Bullish if MACD > signal; momentum Strengthening if histogram > 0.
    Inputs: closing prices ordered oldest first; fast (12), slow (26), signal (9) periods. Needs ≥ slow + signal prices.
    Returns: macd_line, signal_line, histogram, crossover (Bullish / Bearish), momentum (Strengthening / Weakening).
    Related: technical_rsi, technical_ema.
    Source: fin-research-agent."""
    return q.compute_macd(prices, fast, slow, signal)


@guarded
def technical_bollinger_bands(prices: list[float], period: int = 20, num_std: float = 2.0) -> dict:
    """Compute Bollinger Bands: a moving average with bands two standard deviations above and below.
    Use when: judging whether price is stretched relative to recent volatility, or volatility is contracting.
    Logic: Middle = SMA(period); σ = population std dev of the same window; upper / lower = middle ± num_std·σ; bandwidth = (upper − lower)/middle × 100; %B = (price − lower)/(upper − lower); position vs bands.
    Inputs: prices ordered oldest first; period (20); num_std (2).
    Returns: upper_band, middle_band, lower_band, current_price, bandwidth_pct, percent_b (0 = lower band, 1 = upper band), position.
    Related: technical_atr, quant_historical_volatility.
    Source: fin-research-agent."""
    return q.compute_bollinger_bands(prices, period, num_std)


@guarded
def technical_atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> dict:
    """Compute the Average True Range (ATR), the average daily trading range — a volatility measure in price terms.
    Use when: setting stop-loss distances or position sizes, or comparing day-to-day volatility.
    Logic: True range = max(high − low, |high − prev close|, |low − prev close|); ATR = simple mean of the last `period` true ranges.
    Inputs: highs, lows and closes, ordered oldest first, same length; period (14).
    Returns: atr (in price units), period.
    Related: technical_bollinger_bands, quant_historical_volatility.
    Source: fin-research-agent."""
    return {"atr": q.compute_atr(highs, lows, closes, period), "period": period}


@guarded
def technical_fetch_price_context(ticker: str) -> dict:
    """Fetch a stock's recent price context: 52-week range and position, 30 / 90 / 200-day moving averages and volume.
    Use when: you need a quick read of where the price sits versus its range and trend, without supplying prices.
    Logic: yfinance 1-year daily history: 52-week high / low and position = (price − low)/(high − low); SMA 30 / 90 / 200 and % distance; last volume vs 90-day average.
    Inputs: ticker (Yahoo Finance symbol).
    Returns: current price, 52-week high / low and position, SMA 30 / 90 / 200 vs price, volume vs 90-day average.
    Related: technical_fetch_momentum, technical_sma.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from market.price_context import PriceContextLoader
    return PriceContextLoader().fetch(ticker.upper())


@guarded
def technical_fetch_momentum(ticker: str, sector: str = "General") -> dict:
    """Fetch total returns over 1m, 3m, 6m, 12m, 3y and 5y versus the S&P 500 (SPY), the sector ETF and industry peers.
    Use when: checking relative performance — is the stock beating its market, sector and peers?
    Logic: yfinance 5-year daily closes; return = close[-1]/close[-N] − 1 for N = 21, 63, 126, 252, 756, 1260 trading days; compared with SPY and the sector SPDR ETF; peer rank = percentile vs yfinance industry top companies.
    Inputs: ticker; sector (e.g. 'Technology', 'Energy', 'Financials'; 'General' skips the sector ETF).
    Returns: returns by horizon for the stock, SPY, sector ETF and peers, and the stock's percentile rank among peers.
    Related: technical_fetch_price_context, valuation_fetch_peer_comparison.
    Source: pipeline (needs EQUITY_PIPELINE_PATH)."""
    pipeline_root()
    from market.momentum import MomentumLoader
    return MomentumLoader().fetch(ticker.upper(), sector=sector)
