from __future__ import annotations

import argparse
import json
from datetime import date

from ais.backtest.engine import BacktestConfig
from ais.backtest.pipeline import AISBacktestConfig, run_ais_backtest_from_prices
from ais.backtest.report import print_backtest_report
from ais.input.assets import tickers_for_universe
from ais.input.prices import load_prices_from_database
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.frontier import DEFAULT_RISK_GRID
from ais.portfolio.ranking import TopBottomConfig
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


def _parse_risk_grid(raw_value: str) -> list[float]:
    values = [float(value.strip()) for value in raw_value.split(",") if value.strip()]
    if not values:
        raise argparse.ArgumentTypeError("risk grid cannot be empty")
    if any(value <= 0.0 for value in values):
        raise argparse.ArgumentTypeError("risk grid values must be positive")
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AIS weekly long/short backtester.")
    parser.add_argument("--start", help="Start date, YYYY-MM-DD.")
    parser.add_argument("--end", default=str(date.today()), help="End date, YYYY-MM-DD.")
    parser.add_argument("--table", default="daily_bars", help="Database price table.")
    parser.add_argument(
        "--universe",
        choices=["tradable-etfs", "all"],
        default="tradable-etfs",
        help="Asset universe. The default excludes risk-free proxies, indicators, and futures proxies.",
    )
    parser.add_argument("--ticker", nargs="+", help="Explicit ticker override.")
    parser.add_argument("--initial-capital", type=float, default=100000.0)
    parser.add_argument("--transaction-cost-bps", type=float, default=5.0)
    parser.add_argument("--min-history-weeks", type=int, default=156)
    parser.add_argument("--forecast-lookback-weeks", type=int, default=156)
    parser.add_argument("--min-forecast-observations", type=int, default=52)
    parser.add_argument("--forecast-clip", type=float, default=0.05)
    parser.add_argument("--covariance-lookback-weeks", type=int, default=52)
    parser.add_argument("--risk-free-lookback-weeks", type=int, default=13)
    parser.add_argument("--include-ml", action="store_true", help="Include random-forest signal refinement during each walk-forward rebalance.")
    parser.add_argument(
        "--no-feature-store",
        action="store_true",
        help="Force the backtest to recalculate signals and weekly returns instead of using stored derived data.",
    )
    parser.add_argument("--risk-aversion", type=float, default=4.0)
    parser.add_argument("--uncertainty-aversion", type=float, default=2.0)
    parser.add_argument("--l2-regularization", type=float, default=0.05)
    parser.add_argument("--max-iterations", type=int, default=20000)
    parser.add_argument("--step-size", type=float, default=0.02)
    parser.add_argument("--tolerance", type=float, default=1e-8)
    parser.add_argument("--min-weight", type=float, default=-0.10, help="Largest short per asset.")
    parser.add_argument("--max-weight", type=float, default=0.10, help="Largest long per asset.")
    parser.add_argument("--net-exposure", type=float, default=0.0, help="Target sum of signed weights.")
    parser.add_argument("--gross-exposure", type=float, default=1.0, help="Target total long plus short exposure.")
    parser.add_argument(
        "--strategy",
        choices=["optimizer", "top-bottom"],
        default="optimizer",
        help="Portfolio construction strategy.",
    )
    parser.add_argument("--long-count", type=int, default=5, help="Number of top-ranked assets to hold long.")
    parser.add_argument("--short-count", type=int, default=5, help="Number of bottom-ranked assets to hold short.")
    parser.add_argument(
        "--weighting",
        choices=["equal", "inverse-vol"],
        default="equal",
        help="Weighting method for top-bottom portfolios.",
    )
    parser.add_argument(
        "--rank-by",
        choices=["composite", "expected-return"],
        default="composite",
        help="Input used to rank top-bottom portfolios.",
    )
    parser.add_argument(
        "--min-signal-spread",
        type=float,
        default=0.0,
        help="Skip top-bottom trades unless average long score exceeds average short score by this amount.",
    )
    parser.add_argument(
        "--exit-weekly",
        action="store_true",
        help="Exit to cash at each weekly exit date. By default, positions are held until the next rebalance.",
    )
    parser.add_argument(
        "--max-turnover",
        type=float,
        help="Optional maximum gross turnover per rebalance, e.g. 1.0 for 100%%.",
    )
    parser.add_argument(
        "--stop-loss-pct",
        type=float,
        help="Optional close-to-close stop loss per position, e.g. 0.05 for 5%%.",
    )
    parser.add_argument(
        "--risk-grid",
        type=_parse_risk_grid,
        default=DEFAULT_RISK_GRID,
        help="Comma-separated risk-aversion values for robust frontier selection.",
    )
    parser.add_argument("--single-portfolio", action="store_true", help="Use --risk-aversion directly instead of frontier selection.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    parser.add_argument("--indent", type=int, default=2)
    args = parser.parse_args()

    tickers = [ticker.upper() for ticker in args.ticker] if args.ticker else tickers_for_universe(args.universe)
    prices = load_prices_from_database(
        tickers=tickers,
        start=args.start,
        end=args.end,
        table_name=args.table,
    )
    config = AISBacktestConfig(
        execution=BacktestConfig(
            initial_capital=args.initial_capital,
            transaction_cost_bps=args.transaction_cost_bps,
        ),
        optimizer=RobustOptimizerConfig(
            risk_aversion=args.risk_aversion,
            uncertainty_aversion=args.uncertainty_aversion,
            l2_regularization=args.l2_regularization,
            max_iterations=args.max_iterations,
            step_size=args.step_size,
            tolerance=args.tolerance,
            constraints=OptimizerConstraints(
                min_weight=args.min_weight,
                max_weight=args.max_weight,
                target_sum=args.net_exposure,
                gross_exposure=args.gross_exposure,
            ),
        ),
        forecast=WeeklyReturnForecastConfig(
            lookback_weeks=args.forecast_lookback_weeks,
            min_observations=args.min_forecast_observations,
            forecast_clip=args.forecast_clip,
        ),
        covariance_lookback_weeks=args.covariance_lookback_weeks,
        min_history_weeks=args.min_history_weeks,
        risk_aversion_grid=args.risk_grid,
        use_frontier=not args.single_portfolio,
        risk_free_lookback_weeks=args.risk_free_lookback_weeks,
        include_ml=args.include_ml,
        use_feature_store=not args.no_feature_store,
        strategy=args.strategy,
        top_bottom=TopBottomConfig(
            long_count=args.long_count,
            short_count=args.short_count,
            gross_exposure=args.gross_exposure,
            weighting=args.weighting,
            min_signal_spread=args.min_signal_spread,
        ),
        rank_by=args.rank_by,
        exit_weekly=args.exit_weekly,
        max_turnover=args.max_turnover,
        stop_loss_pct=args.stop_loss_pct,
    )
    result = run_ais_backtest_from_prices(prices, config=config)

    if args.json:
        print(json.dumps(result.as_dict(), indent=args.indent))
        return

    print_backtest_report(result)


if __name__ == "__main__":
    main()
