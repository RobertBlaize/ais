from __future__ import annotations

from dataclasses import replace

import numpy as np

from ais.portfolio.optimizer import optimize_robust_portfolio
from ais.portfolio.types import (
    EfficientFrontierResult,
    FrontierPoint,
    PortfolioOptimizationResult,
    RobustOptimizerConfig,
)


DEFAULT_RISK_GRID = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0]


def optimize_robust_frontier(
    assets: list[str],
    expected_returns: list[float],
    covariance_matrix: list[list[float]],
    uncertainty: list[float],
    config: RobustOptimizerConfig | None = None,
    risk_aversion_grid: list[float] | None = None,
    weekly_risk_free_rate: float = 0.0,
) -> EfficientFrontierResult:
    cfg = config or RobustOptimizerConfig()
    grid = risk_aversion_grid or DEFAULT_RISK_GRID
    if not grid:
        raise ValueError("risk_aversion_grid cannot be empty")

    points: list[FrontierPoint] = []
    for risk_aversion in grid:
        if risk_aversion <= 0.0:
            raise ValueError("risk_aversion values must be positive")
        point_config = replace(cfg, risk_aversion=risk_aversion)
        result = optimize_robust_portfolio(
            assets=assets,
            expected_returns=expected_returns,
            covariance_matrix=covariance_matrix,
            uncertainty=uncertainty,
            config=point_config,
        )
        result = replace(result, weekly_risk_free_rate=weekly_risk_free_rate)
        points.append(_make_frontier_point(risk_aversion, result, point_config))

    successful_points = [point for point in points if point.result.success]
    if not successful_points:
        raise RuntimeError("no successful frontier portfolios were produced")

    selected = max(successful_points, key=lambda point: point.robust_information_ratio)
    return EfficientFrontierResult(
        selected=selected.result,
        selected_risk_aversion=selected.risk_aversion,
        selected_robust_information_ratio=selected.robust_information_ratio,
        frontier=points,
    )


def _make_frontier_point(
    risk_aversion: float,
    result: PortfolioOptimizationResult,
    config: RobustOptimizerConfig,
) -> FrontierPoint:
    robust_alpha = (
        result.expected_portfolio_return
        - config.uncertainty_aversion * result.robust_penalty
    )
    if result.portfolio_volatility <= 0.0:
        robust_information_ratio = float("-inf")
    else:
        robust_information_ratio = robust_alpha / result.portfolio_volatility
    if not np.isfinite(robust_information_ratio):
        robust_information_ratio = float("-inf")

    return FrontierPoint(
        risk_aversion=risk_aversion,
        expected_weekly_alpha=result.expected_portfolio_return,
        weekly_volatility=result.portfolio_volatility,
        robust_penalty=result.robust_penalty,
        robust_information_ratio=robust_information_ratio,
        result=result,
    )
