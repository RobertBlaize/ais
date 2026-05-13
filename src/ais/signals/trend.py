# The trend signal combines short-term and long-term exponential moving 
# averages (EMAs) with the slope of log prices to capture both momentum 
# and trend strength. The EMAs provide a smoothed view of price action, 
# while the slope component identifies the direction and steepness of trends. 
# By weighting these components, the signal aims to reflect the overall 
# trending behavior of the asset, which can be useful for identifying 
# potential entry and exit points in trading strategies. The in input is
# a DataFrame of asset prices, and the output is a normalized signal 
# indicating the strength and direction of the trend.

from __future__ import annotations

import numpy as np
import pandas as pd

from ais.signals.utils import (
    TRADING_DAYS_PER_WEEK,
    normalize_signal,
    rolling_slope,
    validate_prices,
)

def compute_trending_behavior(
    prices: pd.DataFrame,
    short_weeks: int = 4,
    long_weeks: int = 26,
) -> pd.DataFrame:
    data = validate_prices(prices)
    short_span = max(2, short_weeks * TRADING_DAYS_PER_WEEK)
    long_span = max(short_span + 1, long_weeks * TRADING_DAYS_PER_WEEK)

    short_ema = data.ewm(span=short_span, adjust=False).mean()
    long_ema = data.ewm(span=long_span, adjust=False).mean()
    ema_component = (short_ema - long_ema) / data

    log_prices = np.log(data.clip(lower=1e-6))
    slope_component = log_prices.rolling(
        window=long_span,
        min_periods=max(10, long_span // 2),
    ).apply(rolling_slope, raw=True)

    raw_signal = 0.6 * ema_component + 0.4 * slope_component
    return normalize_signal(raw_signal) # Returns normalized trend signal in range [-1, 1]
