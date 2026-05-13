# This module provides utility functions for signal processing in the AIS 
# project. It includes functions for validating price data, normalizing 
# signals, calculating rolling slopes, and building macroeconomic proxies 
# from price data.

from __future__ import annotations

import numpy as np
import pandas as pd


TRADING_DAYS_PER_WEEK = 5
BUSINESS_FREQ = "B"


def validate_prices(prices: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(prices, pd.DataFrame):
        raise TypeError("prices must be a pandas DataFrame")
    if prices.empty:
        raise ValueError("prices DataFrame is empty")
    if not isinstance(prices.index, pd.DatetimeIndex):
        raise TypeError("prices index must be a DatetimeIndex")

    data = prices.copy()
    data.index = pd.to_datetime(data.index)
    data = data.sort_index()
    return data.asfreq(BUSINESS_FREQ, method="pad")


def normalize_signal(signal: pd.DataFrame) -> pd.DataFrame:
    rolling_scale = (
        signal.abs()
        .rolling(window=TRADING_DAYS_PER_WEEK * 4, min_periods=TRADING_DAYS_PER_WEEK)
        .median()
    )
    scaled = signal.divide(rolling_scale.replace(0.0, np.nan))
    normalized = np.tanh(scaled)
    return normalized.fillna(0.0)


def rolling_slope(values: np.ndarray) -> float:
    if values.size < 2 or np.allclose(values, values[0]):
        return 0.0

    x = np.arange(values.size, dtype=float)
    x -= x.mean()
    y = values - np.mean(values)
    denom = np.sum(x**2)
    if denom == 0.0:
        return 0.0
    return float(np.sum(x * y) / denom)


def build_macro_proxies(prices: pd.DataFrame) -> pd.DataFrame:
    returns = prices.pct_change().fillna(0.0)
    proxy = pd.DataFrame(index=returns.index)
    proxy["growth_proxy"] = returns.mean(axis=1)
    proxy["inflation_proxy"] = (
        returns.rolling(TRADING_DAYS_PER_WEEK).std().mean(axis=1).bfill()
    )
    proxy["policy_proxy"] = (
        returns.rolling(TRADING_DAYS_PER_WEEK * 4).mean().mean(axis=1).bfill()
    )
    proxy["stress_proxy"] = returns.quantile(0.2, axis=1)
    return proxy.fillna(0.0)
