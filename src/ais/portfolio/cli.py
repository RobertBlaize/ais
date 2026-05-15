from __future__ import annotations

import argparse
import json
from datetime import date

from ais.input.prices import load_prices_from_database
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.frontier import DEFAULT_RISK_GRID
from ais.portfolio.pipeline import optimize_frontier_from_prices, optimize_from_prices
from ais.portfolio.report import print_frontier_report, print_optimizer_report
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


def _parse_risk_grid(raw_value: str) -> list[float]:
    values = [float(value.strip()) for value in raw_value.split(",") if value.strip()]
    if not values:
        raise argparse.ArgumentTypeError("risk grid cannot be empty")
    if any(value <= 0.0 for value in values):
        raise argparse.ArgumentTypeError("risk grid values must be positive")
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AIS robust portfolio optimizer.")
    parser.add_argument("--start", help="Start date, YYYY-MM-DD.")
    parser.add_argument("--end", default=str(date.today()), help="End date, YYYY-MM-DD.")
    parser.add_argument("--table", default="daily_bars", help="Database price table.")
    parser.add_argument("--forecast-lookback-weeks", type=int, default=156, help="Training window for weekly forecast calibration.")
    parser.add_argument("--min-forecast-observations", type=int, default=52, help="Minimum weekly observations per asset.")
    parser.add_argument("--forecast-clip", type=float, default=0.05, help="Maximum absolute weekly alpha forecast.")
    parser.add_argument("--covariance-lookback-weeks", type=int, default=52, help="Weekly covariance lookback window.")
    parser.add_argument("--risk-free-lookback-weeks", type=int, default=13, help="Weeks used to estimate the risk-free rate from SGOV/BIL/SHV.")
    parser.add_argument("--weekly-risk-free-rate", type=float, help="Optional weekly risk-free-rate override.")
    parser.add_argument("--include-ml", action="store_true", help="Include random-forest signal refinement.")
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
        "--risk-grid",
        type=_parse_risk_grid,
        default=DEFAULT_RISK_GRID,
        help="Comma-separated risk-aversion values for robust frontier selection.",
    )
    parser.add_argument("--single-portfolio", action="store_true", help="Use --risk-aversion directly instead of frontier selection.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    parser.add_argument("--indent", type=int, default=2)
    args = parser.parse_args()

    prices = load_prices_from_database(
        start=args.start,
        end=args.end,
        table_name=args.table,
    )
    config = RobustOptimizerConfig(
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
    )
    forecast_config = WeeklyReturnForecastConfig(
        lookback_weeks=args.forecast_lookback_weeks,
        min_observations=args.min_forecast_observations,
        forecast_clip=args.forecast_clip,
    )
    if args.single_portfolio:
        result = optimize_from_prices(
            prices,
            config=config,
            forecast_config=forecast_config,
            covariance_lookback_weeks=args.covariance_lookback_weeks,
            weekly_risk_free_rate=args.weekly_risk_free_rate,
            risk_free_lookback_weeks=args.risk_free_lookback_weeks,
            include_ml=args.include_ml,
        )
    else:
        result = optimize_frontier_from_prices(
            prices,
            config=config,
            forecast_config=forecast_config,
            covariance_lookback_weeks=args.covariance_lookback_weeks,
            risk_aversion_grid=args.risk_grid,
            weekly_risk_free_rate=args.weekly_risk_free_rate,
            risk_free_lookback_weeks=args.risk_free_lookback_weeks,
            include_ml=args.include_ml,
        )

    if args.json:
        print(json.dumps(result.as_dict(), indent=args.indent))
        return

    if args.single_portfolio:
        print_optimizer_report(result)
    else:
        print_frontier_report(result)


if __name__ == "__main__":
    main()
