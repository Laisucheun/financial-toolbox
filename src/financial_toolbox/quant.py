"""Quantitative risk & statistics tools (from fin-research-agent's quant_tools.py, MIT).

Price / return lists are ordered **oldest first**.
"""

from __future__ import annotations

from ._common import guarded

from ._vendor.fin_research_agent import quant_tools as q


@guarded
def quant_historical_volatility(prices: list[float], annualize: bool = True) -> dict:
    """Compute realised (historical) volatility from daily prices.
    Use when: measuring how much a price moves, for risk sizing or comparing assets.
    Logic: Log returns ln(Pt/Pt−1); sample std dev (n − 1); × √252 when annualised.
    Inputs: daily prices ordered oldest first; annualize (default true, × √252).
    Returns: volatility (decimal, e.g. 0.25 = 25% a year), annualized.
    Related: quant_value_at_risk, quant_max_drawdown, technical_atr.
    Source: fin-research-agent."""
    return {"volatility": q.compute_historical_volatility(prices, annualize), "annualized": annualize}


@guarded
def quant_max_drawdown(prices: list[float]) -> dict:
    """Compute the largest peak-to-trough fall in a price series.
    Use when: describing worst-case historical loss for a stock, fund or portfolio.
    Logic: Running peak; drawdown = (price − peak)/peak; reports the most negative value × 100 with peak and trough indices.
    Inputs: prices ordered oldest first.
    Returns: max_drawdown_pct (negative, e.g. −30.5), peak_index, trough_index.
    Related: quant_historical_volatility, quant_value_at_risk.
    Source: fin-research-agent."""
    return q.compute_max_drawdown(prices)


@guarded
def quant_value_at_risk(returns: list[float], confidence: float = 0.95) -> dict:
    """Compute historical Value at Risk (VaR): the loss threshold not exceeded at a given confidence.
    Use when: estimating a bad-day loss for a position or portfolio.
    Logic: Historical method: sort returns, VaR = return at index int((1 − confidence) × n). None if < 20 returns.
    Inputs: periodic returns as decimals (≥ 20 observations), oldest first; confidence (default 0.95).
    Returns: var (a return, e.g. −0.025 = 2.5% loss), confidence.
    Related: quant_historical_volatility, quant_skewness_kurtosis.
    Source: fin-research-agent."""
    return {"var": q.compute_var(returns, confidence), "confidence": confidence}


@guarded
def quant_beta(asset_returns: list[float], benchmark_returns: list[float]) -> dict:
    """Compute a stock's beta against a benchmark, with annualised alpha and R².
    Use when: you need market sensitivity for CAPM, or to compare how risky a stock is versus the index.
    Logic: OLS of asset on benchmark: β = cov/var(benchmark) (sample); α = mean(asset) − β·mean(bench), annualised × 252; R² = 1 − SSres/SStot; standard error of β.
    Inputs: asset_returns and benchmark_returns as decimals, same length (≥ 30), oldest first.
    Returns: beta, alpha_annualized, r_squared, standard_error, n_observations, interpretation.
    Related: valuation_capm_cost_of_equity, quant_correlation, quant_linear_regression.
    Source: fin-research-agent."""
    return q.compute_beta(asset_returns, benchmark_returns)


@guarded
def quant_correlation(series_a: list[float], series_b: list[float]) -> dict:
    """Compute the Pearson correlation between two series.
    Use when: checking diversification between assets, or how closely a stock tracks a factor (e.g. oil price).
    Logic: Pearson r = sample cov / (σa·σb); R² = r²; label: > 0.7 strong, > 0.3 moderate, > −0.3 weak, > −0.7 moderate negative, else strong negative.
    Inputs: two series of equal length (≥ 10), ideally returns, oldest first.
    Returns: correlation (−1 to 1), r_squared, n_observations, interpretation.
    Related: quant_beta, quant_linear_regression.
    Source: fin-research-agent."""
    return q.compute_correlation(series_a, series_b)


@guarded
def quant_skewness_kurtosis(returns: list[float]) -> dict:
    """Compute the skewness and excess kurtosis of a return distribution.
    Use when: checking tail risk — whether big losses or extreme moves happen more often than a normal distribution implies.
    Logic: Population moments: skew = mean(z³), excess kurtosis = mean(z⁴) − 3; normal if |skew| < 0.5 and |kurt| < 1, moderate if < 1 and < 3, else highly non-normal.
    Inputs: returns as decimals (≥ 20).
    Returns: skewness, excess_kurtosis, n_observations, normality_flag.
    Related: quant_value_at_risk, quant_historical_volatility.
    Source: fin-research-agent."""
    return q.compute_skewness_kurtosis(returns)


@guarded
def quant_linear_regression(x: list[float], y: list[float], x_label: str = "X", y_label: str = "Y") -> dict:
    """Fit an ordinary least squares line y = a + b·x and test whether the slope is significant.
    Use when: estimating the relationship between two variables (e.g. stock returns vs oil, sales vs GDP).
    Logic: OLS: b = Sxy/Sxx, a = ȳ − b·x̄; R²; SE(b) = √(SSres/(n−2)/Sxx); t = b/SE; significance banded by |t| (> 3 p < 0.01, > 2 p < 0.05, > 1.65 p < 0.10).
    Inputs: x and y series of equal length (≥ 10); optional labels.
    Returns: alpha_intercept, beta_slope, r_squared, t_statistic, p_value_approx, standard_error_beta, interpretation.
    Related: quant_beta, quant_correlation.
    Source: fin-research-agent."""
    return q.simple_linear_regression(x, y, x_label, y_label)


@guarded
def quant_z_score(current_value: float, historical_values: list[float]) -> dict:
    """Compute how many standard deviations the current value sits from its historical average.
    Use when: judging whether a reading (valuation multiple, spread, indicator) is unusually high or low versus history.
    Logic: z = (current − mean)/population std dev of history; percentile band by |z|: > 3 extreme, > 2 very elevated, > 1.5 elevated, > 1 above / below average, else near average.
    Inputs: current_value; historical_values (≥ 10).
    Returns: z_score, historical_mean, historical_std, percentile_label, interpretation.
    Related: valuation_peer_percentile, macro_fred_series.
    Source: fin-research-agent."""
    return q.compute_z_score(current_value, historical_values)
