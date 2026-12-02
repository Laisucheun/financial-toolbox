"""Macro-economic data tools (from fin-research-agent, MIT): FRED, IMF, World Bank, OECD and ECB.

FRED tools need FRED_API_KEY; the IMF, World Bank, OECD and ECB sources are free with no key.
"""

from __future__ import annotations

from ._common import guarded
from ._vendor.fin_research_agent import ecb_data, imf_data, macro_data, oecd_data, worldbank_data


@guarded
def macro_fred_series(series_id: str, observation_start: str | None = None,
                      observation_end: str | None = None) -> dict:
    """Fetch any US economic or market time series from FRED (Federal Reserve Economic Data).
    Use when: you need a specific macro series — inflation (CPIAUCSL), unemployment (UNRATE), 10Y yield (DGS10), Fed funds (FEDFUNDS), GDP (GDPC1), etc.
    Inputs: series_id; optional observation_start / observation_end as 'YYYY-MM-DD'. Needs FRED_API_KEY.
    Returns: title, units, frequency, observations [{date, value}], summary stats.
    Related: macro_recession_indicators, bond_yield_curve_snapshot.
    Source: fin-research-agent."""
    return macro_data.get_series(series_id, observation_start, observation_end)




@guarded
def macro_recession_indicators() -> dict:
    """Fetch a US recession dashboard from FRED in one call.
    Use when: assessing where the US business cycle stands or recession risk.
    Inputs: none. Needs FRED_API_KEY.
    Returns: latest values of the 10Y−3M spread, Sahm rule, unemployment, payrolls, industrial production and financial-stress / conditions indices.
    Related: bond_yield_spread, macro_fred_series, macro_oecd_leading_indicators.
    Source: fin-research-agent."""
    return macro_data.get_recession_indicators()


@guarded
def macro_imf_weo_indicator(indicator_code: str, countries: list[str] | None = None) -> dict:
    """Fetch an IMF World Economic Outlook indicator, including IMF forecasts, for several countries.
    Use when: comparing growth, inflation, unemployment or current accounts across countries, with forward projections.
    Inputs: indicator_code ('NGDP_RPCH' real GDP growth, 'PCPIPCH' inflation, 'LUR' unemployment, 'BCA_NGDPD' current account % GDP); countries as ISO-3 codes (e.g. ['MYS', 'SGP']; default 10 major economies). No key needed.
    Returns: values by country and year (actuals and projections).
    Related: macro_worldbank_data, macro_oecd_economic_outlook.
    Source: fin-research-agent."""
    return imf_data.get_imf_weo_indicator(indicator_code, countries)






@guarded
def macro_worldbank_data(countries: list[str] | None = None, indicators: list[str] | None = None,
                         most_recent_values: int = 5) -> dict:
    """Fetch annual World Bank indicators for one or more countries.
    Use when: you need long-run country data — GDP growth, inflation, unemployment, current account, government debt, trade — e.g. for country risk.
    Inputs: countries as 2-letter ISO codes (e.g. ['MY', 'SG']; default 10 major economies); indicators as World Bank codes (e.g. 'NY.GDP.MKTP.KD.ZG'; default 6 core macro indicators); most_recent_values (years, default 5). No key needed.
    Returns: values by indicator, country and year.
    Related: macro_imf_weo_indicator.
    Source: fin-research-agent."""
    return worldbank_data.get_worldbank_macro_snapshot(
        countries={c: c for c in countries} if countries else None,
        indicators={i: i for i in indicators} if indicators else None,
        most_recent_values=most_recent_values)


@guarded
def macro_oecd_leading_indicators(countries: list[str] | None = None, months_back: int = 24) -> dict:
    """Fetch OECD Composite Leading Indicators (CLI), which signal turning points in the economy about 6–9 months ahead.
    Use when: anticipating expansions or slowdowns across major economies.
    Inputs: countries as ISO-3 codes (default 20 major economies incl. CHN, IND); months_back (24). No key needed.
    Returns: per country latest_period, latest_cli, trend; signal_summary (expanding vs contracting countries); interpretation.
    Related: macro_oecd_economic_outlook, macro_recession_indicators.
    Source: fin-research-agent."""
    return oecd_data.get_oecd_leading_indicators(countries, months_back)


@guarded
def macro_oecd_economic_outlook(countries: list[str] | None = None, years_back: int = 2) -> dict:
    """Fetch OECD Economic Outlook GDP growth projections.
    Use when: you need the OECD's growth forecasts for major economies.
    Inputs: countries as ISO-3 codes (default 10 OECD economies); years_back (2). No key needed.
    Returns: GDP growth projections by country and year.
    Related: macro_imf_weo_indicator, macro_oecd_leading_indicators.
    Source: fin-research-agent."""
    return oecd_data.get_oecd_economic_outlook(countries, years_back)


@guarded
def macro_ecb_policy_rates(months_back: int = 24) -> dict:
    """Fetch European Central Bank policy rates: deposit facility rate and main refinancing rate.
    Use when: you need euro-area interest-rate policy or its recent path.
    Inputs: months_back (default 24). No key needed.
    Returns: deposit_facility_rate, main_refinancing_rate (recent observations), interpretation.
    Related: macro_ecb_inflation, macro_ecb_m3_money_supply.
    Source: fin-research-agent."""
    return ecb_data.get_ecb_policy_rates(months_back)


@guarded
def macro_ecb_inflation(months_back: int = 24) -> dict:
    """Fetch euro-area HICP inflation, headline and core (excluding food and energy).
    Use when: analysing euro-area inflation versus the ECB's 2% target.
    Inputs: months_back (default 24). No key needed.
    Returns: headline_hicp, core_hicp (recent observations), interpretation.
    Related: macro_ecb_policy_rates.
    Source: fin-research-agent."""
    return ecb_data.get_ecb_inflation(months_back)


@guarded
def macro_ecb_m3_money_supply(months_back: int = 24) -> dict:
    """Fetch euro-area M3 money supply annual growth.
    Use when: gauging euro-area monetary conditions and liquidity.
    Inputs: months_back (default 24). No key needed.
    Returns: recent M3 annual growth observations, interpretation.
    Related: macro_ecb_policy_rates, macro_ecb_inflation.
    Source: fin-research-agent."""
    return ecb_data.get_ecb_m3_money_supply(months_back)

