from __future__ import annotations

from ais.portfolio.types import EfficientFrontierResult, PortfolioOptimizationResult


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
    print("Ticker    Side      Weight    Expected Weekly Alpha     Forecast Risk")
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
    print(f"Expected weekly alpha:  {result.expected_portfolio_return:.2%}")
    print(f"Weekly risk-free rate:  {result.weekly_risk_free_rate:.2%}")
    print(f"Expected weekly return: {result.expected_weekly_portfolio_return:.2%}")
    print(f"Weekly volatility:      {result.portfolio_volatility:.2%}")
    print(f"Weekly Sharpe:          {result.weekly_sharpe_ratio:.3f}")
    print(f"Weekly information ratio:     {result.weekly_information_ratio:.3f}")
    print(f"Annualized alpha:       {result.annualized_expected_alpha:.2%}")
    print(f"Annualized risk-free:   {result.annualized_risk_free_rate:.2%}")
    print(f"Annualized return:      {result.annualized_expected_portfolio_return:.2%}")
    print(f"Annualized volatility:  {result.annualized_volatility:.2%}")
    print(f"Annualized Sharpe:      {result.annualized_sharpe_ratio:.3f}")
    print(f"Annualized information ratio: {result.annualized_information_ratio:.3f}")
    print(f"Robust penalty:  {result.robust_penalty:.6f}")
    print(f"Objective value: {result.objective_value:.6f}")


def print_frontier_report(result: EfficientFrontierResult) -> None:
    print_optimizer_report(result.selected)
    print("\nRobust Frontier")
    print("Risk Aversion    Weekly Alpha    Weekly Vol    Robust IR    Selected")
    for point in result.frontier:
        selected = "*" if point.risk_aversion == result.selected_risk_aversion else ""
        print(
            f"{point.risk_aversion:>13.2f}"
            f" {point.expected_weekly_alpha:>15.2%}"
            f" {point.weekly_volatility:>13.2%}"
            f" {point.robust_information_ratio:>12.3f}"
            f" {selected:>11}"
        )

    print(
        "\nSelected risk aversion: "
        f"{result.selected_risk_aversion:.2f} "
        f"(robust IR {result.selected_robust_information_ratio:.3f})"
    )
