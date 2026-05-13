from __future__ import annotations

from ais import _ais_native
from ais.portfolio.types import (
    PortfolioOptimizationResult,
    RobustOptimizerConfig,
)


def optimize_robust_portfolio(
    assets: list[str],
    expected_returns: list[float],
    covariance_matrix: list[list[float]],
    uncertainty: list[float] | None = None,
    config: RobustOptimizerConfig | None = None,
) -> PortfolioOptimizationResult:
    cfg = config or RobustOptimizerConfig()
    normalized_assets = [asset.upper() for asset in assets]
    uncertainty_values = uncertainty or [0.05] * len(normalized_assets)

    native_result = _ais_native.optimize_robust_portfolio(
        normalized_assets,
        expected_returns,
        covariance_matrix,
        uncertainty_values,
        cfg.risk_aversion,
        cfg.uncertainty_aversion,
        cfg.l2_regularization,
        cfg.constraints.min_weight,
        cfg.constraints.max_weight,
        cfg.constraints.target_sum,
        cfg.constraints.gross_exposure,
        cfg.constraints.respect_signal_direction,
        cfg.constraints.signal_deadband,
        cfg.max_iterations,
        cfg.step_size,
        cfg.tolerance,
    )

    return PortfolioOptimizationResult(
        assets=list(native_result.assets),
        weights=list(native_result.weights),
        expected_returns=expected_returns,
        covariance_matrix=covariance_matrix,
        uncertainty=uncertainty_values,
        expected_portfolio_return=float(native_result.expected_portfolio_return),
        portfolio_volatility=float(native_result.portfolio_volatility),
        robust_penalty=float(native_result.robust_penalty),
        objective_value=float(native_result.objective_value),
        success=bool(native_result.success),
        message=str(native_result.message),
    )
