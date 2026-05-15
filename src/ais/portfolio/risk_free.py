from __future__ import annotations

import pandas as pd

from ais.input.assets import ETF_GROUPS
from ais.portfolio.forecast import compute_weekly_strategy_returns


DEFAULT_RISK_FREE_ASSETS = tuple(asset[0] for asset in ETF_GROUPS["risk_free"])


def estimate_weekly_risk_free_rate(
    prices: pd.DataFrame,
    risk_free_assets: tuple[str, ...] = DEFAULT_RISK_FREE_ASSETS,
    lookback_weeks: int = 13,
) -> float:
    weekly_returns = compute_weekly_strategy_returns(prices)
    available_assets = [
        asset for asset in risk_free_assets if asset in weekly_returns.columns
    ]
    if not available_assets:
        return 0.0

    recent_returns = weekly_returns[available_assets].tail(lookback_weeks)
    if recent_returns.empty:
        return 0.0

    weekly_rate = recent_returns.median(axis=1).dropna().mean()
    if pd.isna(weekly_rate):
        return 0.0
    return float(weekly_rate)
