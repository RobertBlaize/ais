# The relative strength signal ranks assets based on their trailing 
# returns over a specified lookback period. This module computes the 
# signal by calculating the percentage change in prices over the 
# lookback period, ranking the assets, and then normalizing the ranks 
# to a range of -1 to 1. The signal is smoothed using a rolling average 
# to reduce noise. Its inputs is a DataFrame of asset prices, and its 
# output is a DataFrame of relative strength signals for each asset.

from __future__ import annotations

import pandas as pd

from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


def compute_relative_strength(
    prices: pd.DataFrame,
    lookback_weeks: int = 12,
) -> pd.DataFrame:
    data = validate_prices(prices)
    horizon = max(1, lookback_weeks * TRADING_DAYS_PER_WEEK)
    trailing_returns = data.pct_change(periods=horizon, fill_method=None)

    strength = trailing_returns.rank(axis=1, pct=True)
    strength = strength.rolling(TRADING_DAYS_PER_WEEK, min_periods=1).mean()
    signal = (strength * 2.0) - 1.0
    return signal.fillna(0.0)
