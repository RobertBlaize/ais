from __future__ import annotations

import argparse
import json
from datetime import date

from ais.input.prices import load_prices_from_database
from ais.portfolio.pipeline import optimize_from_prices
from ais.portfolio.report import print_optimizer_report
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AIS robust portfolio optimizer.")
    parser.add_argument("--start", help="Start date, YYYY-MM-DD.")
    parser.add_argument("--end", default=str(date.today()), help="End date, YYYY-MM-DD.")
    parser.add_argument("--table", default="daily_bars", help="Database price table.")
    parser.add_argument("--return-scale", type=float, default=0.10)
    parser.add_argument("--covariance-lookback-days", type=int, default=252)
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
    result = optimize_from_prices(
        prices,
        config=config,
        expected_return_scale=args.return_scale,
        covariance_lookback_days=args.covariance_lookback_days,
    )

    if args.json:
        print(json.dumps(result.as_dict(), indent=args.indent))
        return

    print_optimizer_report(result)


if __name__ == "__main__":
    main()
