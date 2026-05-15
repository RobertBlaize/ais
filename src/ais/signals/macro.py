from __future__ import annotations

import numpy as np
import pandas as pd

from ais.input.macro import load_macro_features_from_database
from ais.signals.utils import (
    BUSINESS_FREQ,
    TRADING_DAYS_PER_WEEK,
    normalize_signal,
    validate_prices,
)


def compute_macro_sensitivity(
    prices: pd.DataFrame,
    macro_data: pd.DataFrame | None = None,
    window_weeks: int = 13,
) -> pd.DataFrame:
    data = validate_prices(prices)
    returns = data.pct_change(fill_method=None)

    macro = macro_data.copy() if macro_data is not None else _load_macro_data_for_prices(data)
    if macro.empty:
        return pd.DataFrame(0.0, index=data.index, columns=data.columns)

    macro.index = pd.to_datetime(macro.index)
    macro = macro.asfreq(BUSINESS_FREQ, method="pad")
    macro = macro.reindex(returns.index).ffill()
    macro = macro.dropna(axis=1, how="all")
    if macro.empty:
        return pd.DataFrame(0.0, index=data.index, columns=data.columns)

    window = max(10, window_weeks * TRADING_DAYS_PER_WEEK)
    rolling_std = macro.rolling(window).std().replace(0.0, np.nan)
    macro_z = (macro - macro.rolling(window).mean()) / rolling_std
    macro_z = macro_z.fillna(0.0).clip(-3.0, 3.0)

    sensitivity = pd.DataFrame(0.0, index=returns.index, columns=returns.columns)
    for factor in macro.columns:
        corr = returns.rolling(window).corr(macro[factor])
        weighted = corr.mul(macro_z[factor], axis=0)
        sensitivity = sensitivity.add(weighted, fill_value=0.0)

    sensitivity = sensitivity.reindex(data.index).ffill()
    return normalize_signal(sensitivity)


def _load_macro_data_for_prices(prices: pd.DataFrame) -> pd.DataFrame:
    try:
        return load_macro_features_from_database(
            start=str(prices.index.min().date()),
            end=str(prices.index.max().date()),
        )
    except Exception:
        return pd.DataFrame(dtype=float)
