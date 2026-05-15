from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Any


WEEKS_PER_YEAR = 52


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
    weekly_risk_free_rate: float = 0.0

    @property
    def expected_weekly_alpha(self) -> float:
        return self.expected_portfolio_return

    @property
    def expected_weekly_portfolio_return(self) -> float:
        return self.weekly_risk_free_rate + self.expected_weekly_alpha

    @property
    def annualized_expected_alpha(self) -> float:
        return _annualize_return(self.expected_weekly_alpha)

    @property
    def annualized_risk_free_rate(self) -> float:
        return _annualize_return(self.weekly_risk_free_rate)

    @property
    def annualized_expected_portfolio_return(self) -> float:
        return _annualize_return(self.expected_weekly_portfolio_return)

    @property
    def annualized_volatility(self) -> float:
        return self.portfolio_volatility * sqrt(WEEKS_PER_YEAR)

    @property
    def weekly_information_ratio(self) -> float:
        if self.portfolio_volatility <= 0.0:
            return float("inf")
        return self.expected_weekly_alpha / self.portfolio_volatility

    @property
    def annualized_information_ratio(self) -> float:
        return self.weekly_information_ratio * sqrt(WEEKS_PER_YEAR)

    @property
    def weekly_sharpe_ratio(self) -> float:
        if self.portfolio_volatility <= 0.0:
            return float("inf")
        excess_return = self.expected_weekly_portfolio_return - self.weekly_risk_free_rate
        return excess_return / self.portfolio_volatility

    @property
    def annualized_sharpe_ratio(self) -> float:
        return self.weekly_sharpe_ratio * sqrt(WEEKS_PER_YEAR)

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
            "expected_weekly_alpha": self.expected_weekly_alpha,
            "annualized_expected_alpha": self.annualized_expected_alpha,
            "weekly_risk_free_rate": self.weekly_risk_free_rate,
            "annualized_risk_free_rate": self.annualized_risk_free_rate,
            "expected_weekly_portfolio_return": self.expected_weekly_portfolio_return,
            "annualized_expected_portfolio_return": self.annualized_expected_portfolio_return,
            "annualized_volatility": self.annualized_volatility,
            "weekly_information_ratio": self.weekly_information_ratio,
            "annualized_information_ratio": self.annualized_information_ratio,
            "weekly_sharpe_ratio": self.weekly_sharpe_ratio,
            "annualized_sharpe_ratio": self.annualized_sharpe_ratio,
            "expected_portfolio_return": self.expected_portfolio_return,
            "portfolio_volatility": self.portfolio_volatility,
            "robust_penalty": self.robust_penalty,
            "objective_value": self.objective_value,
            "success": self.success,
            "message": self.message,
        }


@dataclass(frozen=True)
class FrontierPoint:
    risk_aversion: float
    expected_weekly_alpha: float
    weekly_volatility: float
    robust_penalty: float
    robust_information_ratio: float
    result: PortfolioOptimizationResult

    def as_dict(self) -> dict[str, Any]:
        return {
            "risk_aversion": self.risk_aversion,
            "expected_weekly_alpha": self.expected_weekly_alpha,
            "weekly_volatility": self.weekly_volatility,
            "robust_penalty": self.robust_penalty,
            "robust_information_ratio": self.robust_information_ratio,
            "result": self.result.as_dict(),
        }


@dataclass(frozen=True)
class EfficientFrontierResult:
    selected: PortfolioOptimizationResult
    selected_risk_aversion: float
    selected_robust_information_ratio: float
    frontier: list[FrontierPoint]

    def as_dict(self) -> dict[str, Any]:
        return {
            "selected_risk_aversion": self.selected_risk_aversion,
            "selected_robust_information_ratio": self.selected_robust_information_ratio,
            "selected": self.selected.as_dict(),
            "frontier": [point.as_dict() for point in self.frontier],
        }


def _annualize_return(weekly_return: float) -> float:
    return (1.0 + weekly_return) ** WEEKS_PER_YEAR - 1.0
