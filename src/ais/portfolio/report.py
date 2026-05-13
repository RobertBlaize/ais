from __future__ import annotations

from ais.portfolio.types import PortfolioOptimizationResult


def _direction(weight: float) -> str:
    if weight > 1e-8:
        return "Long"
    if weight < -1e-8:
        return "Short"
    return "Flat"


def print_optimizer_report(result: PortfolioOptimizationResult) -> None:
    print("\nRobust Portfolio Optimizer (C++ binding)")
    print("=" * 40)
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")

    print("\nAllocation")
    print("Ticker    Side      Weight    Expected Return    Uncertainty")
    for asset, weight, expected_return, uncertainty in zip(
        result.assets,
        result.weights,
        result.expected_returns,
        result.uncertainty,
        strict=True,
    ):
        display_weight = 0.0 if abs(weight) < 0.00005 else weight
        print(
            f"{asset:<8} {_direction(weight):<6} {display_weight:>9.2%}"
            f" {expected_return:>16.2%} {uncertainty:>13.2%}"
        )

    print("\nPortfolio Diagnostics")
    long_exposure = sum(max(weight, 0.0) for weight in result.weights)
    short_exposure = sum(max(-weight, 0.0) for weight in result.weights)
    net_exposure = sum(result.weights)
    net_exposure = 0.0 if abs(net_exposure) < 0.00005 else net_exposure
    print(f"Net exposure:     {net_exposure:.2%}")
    print(f"Gross exposure:   {long_exposure + short_exposure:.2%}")
    print(f"Long exposure:    {long_exposure:.2%}")
    print(f"Short exposure:   {short_exposure:.2%}")
    print(f"Expected return: {result.expected_portfolio_return:.2%}")
    print(f"Volatility:      {result.portfolio_volatility:.2%}")
    print(f"Robust penalty:  {result.robust_penalty:.6f}")
    print(f"Objective value: {result.objective_value:.6f}")
