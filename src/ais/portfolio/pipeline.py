from __future__ import annotations

from dataclasses import replace

import pandas as pd

from ais.portfolio.forecast import (
    WeeklyReturnForecastConfig,
    calibrate_weekly_expected_returns,
    compute_weekly_strategy_returns,
)
from ais.portfolio.frontier import optimize_robust_frontier
from ais.portfolio.optimizer import optimize_robust_portfolio
from ais.portfolio.risk_free import estimate_weekly_risk_free_rate
from ais.portfolio.types import (
    EfficientFrontierResult,
    PortfolioOptimizationResult,
    RobustOptimizerConfig,
)
from ais.signals.package import generate_signal_package
from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


def build_weekly_optimizer_inputs(
    prices: pd.DataFrame,
    forecast_config: WeeklyReturnForecastConfig | None = None,
    covariance_lookback_weeks: int = 52,
    include_ml: bool = True,
    precomputed_composite_signals: pd.DataFrame | None = None,
    precomputed_weekly_returns: pd.DataFrame | None = None,
) -> tuple[list[str], list[float], list[list[float]], list[float]]:
    data = validate_prices(prices)
    if len(data) < TRADING_DAYS_PER_WEEK * 8:
        raise ValueError("at least eight weeks of prices are required")

    if precomputed_composite_signals is None:
        signals = generate_signal_package(data, include_ml=include_ml)
        composite_signals = signals["composite"]
    else:
        composite_signals = precomputed_composite_signals.reindex(
            index=data.index,
            columns=data.columns,
        ).ffill()

    forecast = calibrate_weekly_expected_returns(
        data,
        composite_signals,
        config=forecast_config,
        weekly_returns=precomputed_weekly_returns,
    )

    weekly_returns = (
        compute_weekly_strategy_returns(data)
        if precomputed_weekly_returns is None
        else precomputed_weekly_returns.reindex(columns=data.columns)
    )
    recent_returns = weekly_returns.tail(covariance_lookback_weeks)
    covariance = recent_returns.cov().reindex(index=data.columns, columns=data.columns)
    covariance = covariance.fillna(0.0)
    for asset in data.columns:
        if covariance.loc[asset, asset] <= 0.0:
            covariance.loc[asset, asset] = 1e-8

    return (
        list(data.columns),
        forecast.expected_returns.tolist(),
        covariance.values.tolist(),
        forecast.uncertainty.tolist(),
    )


def optimize_from_prices(
    prices: pd.DataFrame,
    config: RobustOptimizerConfig | None = None,
    forecast_config: WeeklyReturnForecastConfig | None = None,
    covariance_lookback_weeks: int = 52,
    weekly_risk_free_rate: float | None = None,
    risk_free_lookback_weeks: int = 13,
    include_ml: bool = True,
    precomputed_composite_signals: pd.DataFrame | None = None,
    precomputed_weekly_returns: pd.DataFrame | None = None,
) -> PortfolioOptimizationResult:
    data = validate_prices(prices)
    assets, expected_returns, covariance_matrix, uncertainty = build_weekly_optimizer_inputs(
        data,
        forecast_config=forecast_config,
        covariance_lookback_weeks=covariance_lookback_weeks,
        include_ml=include_ml,
        precomputed_composite_signals=precomputed_composite_signals,
        precomputed_weekly_returns=precomputed_weekly_returns,
    )

    result = optimize_robust_portfolio(
        assets=assets,
        expected_returns=expected_returns,
        covariance_matrix=covariance_matrix,
        uncertainty=uncertainty,
        config=config,
    )
    return replace(
        result,
        weekly_risk_free_rate=(
            estimate_weekly_risk_free_rate(data, lookback_weeks=risk_free_lookback_weeks)
            if weekly_risk_free_rate is None
            else weekly_risk_free_rate
        ),
    )


def optimize_frontier_from_prices(
    prices: pd.DataFrame,
    config: RobustOptimizerConfig | None = None,
    forecast_config: WeeklyReturnForecastConfig | None = None,
    covariance_lookback_weeks: int = 52,
    risk_aversion_grid: list[float] | None = None,
    weekly_risk_free_rate: float | None = None,
    risk_free_lookback_weeks: int = 13,
    include_ml: bool = True,
    precomputed_composite_signals: pd.DataFrame | None = None,
    precomputed_weekly_returns: pd.DataFrame | None = None,
) -> EfficientFrontierResult:
    data = validate_prices(prices)
    assets, expected_returns, covariance_matrix, uncertainty = build_weekly_optimizer_inputs(
        data,
        forecast_config=forecast_config,
        covariance_lookback_weeks=covariance_lookback_weeks,
        include_ml=include_ml,
        precomputed_composite_signals=precomputed_composite_signals,
        precomputed_weekly_returns=precomputed_weekly_returns,
    )

    return optimize_robust_frontier(
        assets=assets,
        expected_returns=expected_returns,
        covariance_matrix=covariance_matrix,
        uncertainty=uncertainty,
        config=config,
        risk_aversion_grid=risk_aversion_grid,
        weekly_risk_free_rate=(
            estimate_weekly_risk_free_rate(data, lookback_weeks=risk_free_lookback_weeks)
            if weekly_risk_free_rate is None
            else weekly_risk_free_rate
        ),
    )
