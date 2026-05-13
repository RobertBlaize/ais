from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from ais.signals.utils import TRADING_DAYS_PER_WEEK, normalize_signal, validate_prices


def compute_momentum_signal(
    prices: pd.DataFrame,
    lookback_weeks: Iterable[int] = (4, 12, 26),
) -> pd.DataFrame:
    data = validate_prices(prices)
    log_prices = np.log(data.clip(lower=1e-6))

    momentum = pd.DataFrame(0.0, index=data.index, columns=data.columns)
    total_weight = 0.0

    for idx, weeks in enumerate(lookback_weeks, start=1):
        horizon = max(1, weeks * TRADING_DAYS_PER_WEEK)
        weight = float(idx)
        total_weight += weight
        momentum += weight * (log_prices - log_prices.shift(horizon))

    if total_weight == 0.0:
        raise ValueError("lookback_weeks must contain at least one positive value")

    momentum /= total_weight
    return normalize_signal(momentum)
