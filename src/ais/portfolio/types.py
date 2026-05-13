from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OptimizerConstraints:
    min_weight: float = -0.10
    max_weight: float = 0.10
    target_sum: float = 0.0
    gross_exposure: float = 1.0
    respect_signal_direction: bool = True
    signal_deadband: float = 1e-8


@dataclass(frozen=True)
class RobustOptimizerConfig:
    risk_aversion: float = 4.0
    uncertainty_aversion: float = 2.0
    l2_regularization: float = 0.05
    max_iterations: int = 20000
    step_size: float = 0.02
    tolerance: float = 1e-8
    constraints: OptimizerConstraints = OptimizerConstraints()


@dataclass(frozen=True)
class PortfolioOptimizationResult:
    assets: list[str]
    weights: list[float]
    expected_returns: list[float]
    covariance_matrix: list[list[float]]
    uncertainty: list[float]
    expected_portfolio_return: float
    portfolio_volatility: float
    robust_penalty: float
    objective_value: float
    success: bool
    message: str

    def as_dict(self) -> dict[str, Any]:
        long_exposure = sum(max(weight, 0.0) for weight in self.weights)
        short_exposure = sum(max(-weight, 0.0) for weight in self.weights)
        return {
            "assets": self.assets,
            "weights": dict(zip(self.assets, self.weights, strict=True)),
            "directions": {
                asset: (
                    "long"
                    if weight > 1e-8
                    else "short"
                    if weight < -1e-8
                    else "flat"
                )
                for asset, weight in zip(self.assets, self.weights, strict=True)
            },
            "expected_returns": dict(
                zip(self.assets, self.expected_returns, strict=True)
            ),
            "uncertainty": dict(zip(self.assets, self.uncertainty, strict=True)),
            "net_exposure": sum(self.weights),
            "gross_exposure": long_exposure + short_exposure,
            "long_exposure": long_exposure,
            "short_exposure": short_exposure,
            "expected_portfolio_return": self.expected_portfolio_return,
            "portfolio_volatility": self.portfolio_volatility,
            "robust_penalty": self.robust_penalty,
            "objective_value": self.objective_value,
            "success": self.success,
            "message": self.message,
        }
