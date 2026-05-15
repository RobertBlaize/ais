# This module computes a volatility regime signal based on the ratio of 
# short-term to long-term volatility, using rolling windows and z-scores 
# to identify periods of high or low volatility. The signal is designed 
# to be used in trading strategies that adjust positions based on market 
# volatility. The input is a DataFrame of asset prices, and the output is
# a DataFrame of volatility regime signals, where values close to -1 
# indicate high volatility and values close to 1 indicate low volatility. 
# The function includes parameters for the lengths of the short and long 
# windows, which can be adjusted based on the desired sensitivity to 
# volatility changes. The function also handles edge cases such as zeros 
# and infinities in the volatility ratio, ensuring that the output is 
# robust and reliable for use in trading algorithms.

from __future__ import annotations

import numpy as np
import pandas as pd

from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


def compute_volatility_regime(
    prices: pd.DataFrame,
    short_weeks: int = 4,
    long_weeks: int = 26,
) -> pd.DataFrame:
    data = validate_prices(prices)
    returns = data.pct_change(fill_method=None)
    short_window = max(2, short_weeks * TRADING_DAYS_PER_WEEK)
    long_window = max(short_window + 1, long_weeks * TRADING_DAYS_PER_WEEK)

    short_vol = returns.rolling(short_window).std() * np.sqrt(TRADING_DAYS_PER_WEEK)
    long_vol = returns.rolling(long_window).std() * np.sqrt(TRADING_DAYS_PER_WEEK)

    vol_ratio = short_vol / long_vol.replace(0.0, np.nan)
    vol_ratio = vol_ratio.replace([np.inf, -np.inf], np.nan)
    rolling_mad = vol_ratio.rolling(long_window).apply(
        lambda x: np.mean(np.abs(x - np.nanmean(x))), raw=True
    )
    zscore = (vol_ratio - vol_ratio.rolling(long_window).median()) / (
        rolling_mad.replace(0.0, np.nan)
    )
    signal = -np.tanh(zscore)
    return signal.fillna(0.0)
