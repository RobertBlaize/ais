from __future__ import annotations

from ais.backtest.engine import BacktestResult


def print_backtest_report(result: BacktestResult) -> None:
    print("\nAIS Backtest (C++ binding)")
    print("==========================")
    print(f"Success: {result.success}")
    print(f"Message: {result.message}")

    print("\nPerformance")
    print(f"Date range:            {result.dates[0]} to {result.dates[-1]}")
    print(f"Periods:               {len(result.period_returns)}")
    print(f"Start equity:         ${result.equity_curve[0]:,.2f}")
    print(f"End equity:           ${result.equity_curve[-1]:,.2f}")
    print(f"Total return:          {result.total_return:.2%}")
    print(f"Annualized return:     {result.annualized_return:.2%}")
    print(f"Annualized volatility: {result.annualized_volatility:.2%}")
    print(f"Max drawdown:          {result.max_drawdown:.2%}")
    print(f"Total turnover:        {result.total_turnover:.2%}")
    print(f"Avg turnover/rebal:    {result.average_turnover_per_rebalance:.2%}")
    print(f"Avg net exposure:      {result.average_net_exposure:.2%}")
    print(f"Avg gross exposure:    {result.average_gross_exposure:.2%}")
    print(f"Long contribution:     {result.long_return_contribution:.2%}")
    print(f"Short contribution:    {result.short_return_contribution:.2%}")
    print(f"Transaction costs:    ${result.total_transaction_costs:,.2f}")

    if result.last_active_weights:
        print("\nLast Active Weights")
        print("Ticker    Weight")
        for asset, weight in zip(result.assets, result.last_active_weights, strict=True):
            if abs(weight) < 0.00005:
                weight = 0.0
            print(f"{asset:<8} {weight:>8.2%}")

    print("\nFinal Weights")
    print("Ticker    Weight")
    for asset, weight in zip(result.assets, result.final_weights, strict=True):
        if abs(weight) < 0.00005:
            weight = 0.0
        print(f"{asset:<8} {weight:>8.2%}")
