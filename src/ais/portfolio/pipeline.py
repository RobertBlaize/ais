from __future__ import annotations

import pandas as pd

from ais.portfolio.optimizer import optimize_robust_portfolio
from ais.portfolio.types import PortfolioOptimizationResult, RobustOptimizerConfig
from ais.signals.package import generate_signal_package
from ais.signals.utils import TRADING_DAYS_PER_WEEK, validate_prices


TRADING_DAYS_PER_YEAR = 252


def optimize_from_prices(
    prices: pd.DataFrame,
    config: RobustOptimizerConfig | None = None,
    expected_return_scale: float = 0.10,
    covariance_lookback_days: int = 252,
) -> PortfolioOptimizationResult:
    data = validate_prices(prices)
    if len(data) < TRADING_DAYS_PER_WEEK * 8:
        raise ValueError("at least eight weeks of prices are required")

    signals = generate_signal_package(data)
    composite = signals["composite"].iloc[-1].reindex(data.columns).fillna(0.0)
    expected_returns = (composite * expected_return_scale).tolist()

    returns = data.pct_change().dropna(how="all")
    recent_returns = returns.tail(covariance_lookback_days)
    covariance = recent_returns.cov().reindex(index=data.columns, columns=data.columns)
    covariance = covariance.fillna(0.0) * TRADING_DAYS_PER_YEAR

    # High absolute signal means more conviction; weak signals receive more uncertainty.
    conviction = composite.abs().clip(0.0, 1.0)
    uncertainty = (0.02 + 0.08 * (1.0 - conviction)).tolist()

    return optimize_robust_portfolio(
        assets=list(data.columns),
        expected_returns=expected_returns,
        covariance_matrix=covariance.values.tolist(),
        uncertainty=uncertainty,
        config=config,
    )
