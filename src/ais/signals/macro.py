from __future__ import annotations

import pandas as pd

from ais.signals.utils import (
    BUSINESS_FREQ,
    TRADING_DAYS_PER_WEEK,
    build_macro_proxies,
    normalize_signal,
    validate_prices,
)


def compute_macro_sensitivity(
    prices: pd.DataFrame,
    macro_data: pd.DataFrame | None = None,
    window_weeks: int = 13,
) -> pd.DataFrame:
    data = validate_prices(prices)
    returns = data.pct_change()

    macro = macro_data.copy() if macro_data is not None else build_macro_proxies(data)
    macro.index = pd.to_datetime(macro.index)
    macro = macro.asfreq(BUSINESS_FREQ, method="pad")
    macro = macro.reindex(returns.index).ffill()

    window = max(10, window_weeks * TRADING_DAYS_PER_WEEK)
    macro_z = (macro - macro.rolling(window).mean()) / (
        macro.rolling(window).std().replace(0.0, pd.NA)
    )
    macro_z = macro_z.fillna(0.0).clip(-3.0, 3.0)

    sensitivity = pd.DataFrame(0.0, index=returns.index, columns=returns.columns)
    for factor in macro.columns:
        corr = returns.rolling(window).corr(macro[factor])
        weighted = corr.mul(macro_z[factor], axis=0)
        sensitivity = sensitivity.add(weighted, fill_value=0.0)

    sensitivity = sensitivity.reindex(data.index).ffill()
    return normalize_signal(sensitivity)
