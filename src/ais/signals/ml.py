from __future__ import annotations

import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


def ml_refinement(
    prices: pd.DataFrame,
    feature_map: dict[str, pd.DataFrame],
    horizon_weeks: int = 4,
    n_estimators: int = 200,
    min_samples_leaf: int = 5,
    random_state: int = 42,
) -> pd.DataFrame:
    if not feature_map:
        raise ValueError("feature_map cannot be empty")
    if n_estimators <= 0:
        raise ValueError("n_estimators must be positive")
    if min_samples_leaf <= 0:
        raise ValueError("min_samples_leaf must be positive")

    data = validate_prices(prices)
    horizon = max(1, horizon_weeks * TRADING_DAYS_PER_WEEK)
    future_returns = data.pct_change(periods=horizon, fill_method=None).shift(-horizon)

    stacked_features = pd.concat(feature_map, axis=1)
    stacked_features = stacked_features.reindex(data.index).ffill()
    stacked_features = stacked_features.dropna(how="all")

    refined = pd.DataFrame(0.0, index=data.index, columns=data.columns)

    for ticker in data.columns:
        try:
            x_full = stacked_features.xs(ticker, axis=1, level=1)
        except KeyError:
            continue

        paired = x_full.join(future_returns[[ticker]], how="inner").dropna()
        if paired.empty or paired.shape[0] <= len(feature_map):
            continue

        x_train = paired.drop(columns=[ticker])
        y_train = paired[ticker].values

        model = RandomForestRegressor(
            n_estimators=n_estimators,
            min_samples_leaf=min_samples_leaf,
            random_state=random_state,
            n_jobs=-1,
        )
        model.fit(x_train.values, y_train)

        predictions = pd.Series(model.predict(x_full.values), index=x_full.index)
        scale = predictions.abs().rolling(horizon, min_periods=1).median()
        refined[ticker] = predictions.divide(scale.replace(0.0, pd.NA)).clip(-1.0, 1.0)

    return refined.fillna(0.0)
