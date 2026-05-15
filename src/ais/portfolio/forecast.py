from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ais.signals.utils import validate_prices


@dataclass(frozen=True)
class WeeklyReturnForecastConfig:
    lookback_weeks: int = 156
    min_observations: int = 52
    use_active_returns: bool = True
    ridge_alpha: float = 5.0
    shrinkage_weeks: int = 104
    winsor_quantile: float = 0.02
    forecast_clip: float = 0.05
    uncertainty_floor: float = 0.005
    uncertainty_cap: float = 0.10


@dataclass(frozen=True)
class WeeklyReturnForecast:
    expected_returns: pd.Series
    uncertainty: pd.Series
    training_observations: pd.Series
    current_signal: pd.Series


def compute_weekly_strategy_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Approximate Monday-entry to Friday-exit returns from daily close data."""
    data = validate_prices(prices)
    weekly_groups = data.groupby(data.index.to_period("W-FRI"))
    week_boundaries = [
        (frame.index[0], frame.index[-1])
        for _, frame in weekly_groups
        if not frame.empty
    ]

    rows: list[pd.Series] = []
    signal_dates: list[pd.Timestamp] = []
    for index in range(1, len(week_boundaries)):
        signal_date = week_boundaries[index - 1][1]
        entry_date, exit_date = week_boundaries[index]
        weekly_return = data.loc[exit_date].divide(data.loc[entry_date]).subtract(1.0)
        rows.append(weekly_return)
        signal_dates.append(signal_date)

    if not rows:
        return pd.DataFrame(columns=data.columns, dtype=float)

    return pd.DataFrame(rows, index=pd.DatetimeIndex(signal_dates), columns=data.columns)


def calibrate_weekly_expected_returns(
    prices: pd.DataFrame,
    composite_signals: pd.DataFrame,
    config: WeeklyReturnForecastConfig | None = None,
    weekly_returns: pd.DataFrame | None = None,
) -> WeeklyReturnForecast:
    cfg = config or WeeklyReturnForecastConfig()
    data = validate_prices(prices)
    realized_weekly_returns = (
        compute_weekly_strategy_returns(data)
        if weekly_returns is None
        else weekly_returns.reindex(columns=data.columns)
    )
    if realized_weekly_returns.empty:
        raise ValueError("at least two weeks of prices are required for weekly forecasts")
    training_returns = realized_weekly_returns
    if cfg.use_active_returns:
        training_returns = realized_weekly_returns.sub(
            realized_weekly_returns.median(axis=1),
            axis=0,
        )

    aligned_signals = composite_signals.reindex(training_returns.index)
    if cfg.lookback_weeks > 0:
        aligned_signals = aligned_signals.tail(cfg.lookback_weeks)
        training_returns = training_returns.tail(cfg.lookback_weeks)

    current_signal = composite_signals.iloc[-1].reindex(data.columns).fillna(0.0)
    expected_returns: dict[str, float] = {}
    uncertainty: dict[str, float] = {}
    observations: dict[str, int] = {}

    for asset in data.columns:
        signal = aligned_signals[asset] if asset in aligned_signals else pd.Series(dtype=float)
        outcome = training_returns[asset] if asset in training_returns else pd.Series(dtype=float)
        training = pd.concat([signal, outcome], axis=1, keys=["signal", "outcome"]).dropna()
        observations[asset] = len(training)

        if len(training) < cfg.min_observations:
            expected_returns[asset] = 0.0
            uncertainty[asset] = _fallback_uncertainty(outcome, cfg)
            continue

        x = training["signal"].astype(float)
        y = _winsorize(training["outcome"].astype(float), cfg.winsor_quantile)

        x_mean = float(x.mean())
        y_mean = float(y.mean())
        centered_x = x - x_mean
        centered_y = y - y_mean

        denominator = float((centered_x * centered_x).sum() + cfg.ridge_alpha)
        slope = 0.0 if denominator == 0.0 else float((centered_x * centered_y).sum() / denominator)
        shrinkage = len(training) / (len(training) + cfg.shrinkage_weeks)
        slope *= shrinkage
        intercept = y_mean * shrinkage - slope * x_mean

        forecast = intercept + slope * float(current_signal[asset])
        expected_returns[asset] = float(np.clip(forecast, -cfg.forecast_clip, cfg.forecast_clip))

        fitted = intercept + slope * x
        residual = y - fitted
        residual_std = float(residual.std(ddof=1))
        sample_penalty = np.sqrt(1.0 + cfg.shrinkage_weeks / len(training))
        uncertainty[asset] = float(
            np.clip(
                residual_std * sample_penalty,
                cfg.uncertainty_floor,
                cfg.uncertainty_cap,
            )
        )

    return WeeklyReturnForecast(
        expected_returns=pd.Series(expected_returns).reindex(data.columns).fillna(0.0),
        uncertainty=pd.Series(uncertainty).reindex(data.columns).fillna(cfg.uncertainty_cap),
        training_observations=pd.Series(observations).reindex(data.columns).fillna(0),
        current_signal=current_signal,
    )


def _winsorize(values: pd.Series, quantile: float) -> pd.Series:
    if quantile <= 0.0 or values.empty:
        return values
    lower = values.quantile(quantile)
    upper = values.quantile(1.0 - quantile)
    return values.clip(lower=lower, upper=upper)


def _fallback_uncertainty(values: pd.Series, config: WeeklyReturnForecastConfig) -> float:
    fallback = float(values.dropna().std(ddof=1))
    if not np.isfinite(fallback):
        fallback = config.uncertainty_cap
    return float(np.clip(fallback, config.uncertainty_floor, config.uncertainty_cap))
