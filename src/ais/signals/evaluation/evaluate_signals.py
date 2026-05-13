from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ais.input.prices import load_prices_from_database
from ais.signals.evaluation import (
    SignalEvaluationConfig,
    build_directional_predictions,
    evaluate_directional_predictions,
    evaluate_signal_package,
    summarize_evaluation,
)
from ais.signals.package import generate_signal_package


DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate AIS signals against future returns using database prices."
    )
    parser.add_argument(
        "--tickers",
        nargs="*",
        help="Optional ticker subset. Defaults to every ticker in daily_bars.",
    )
    parser.add_argument("--start", help="Optional start date, YYYY-MM-DD.")
    parser.add_argument("--end", default=str(date.today()), help="End date, YYYY-MM-DD.")
    parser.add_argument("--horizon-weeks", type=int, default=4)
    parser.add_argument("--threshold", type=float, default=0.25)
    parser.add_argument("--table", default="daily_bars")
    parser.add_argument(
        "--output-csv",
        default=str(DEFAULT_OUTPUT_DIR / "signal_predictions.csv"),
        help="Path for row-level prediction-vs-actual CSV output.",
    )
    parser.add_argument(
        "--metrics-csv",
        default=str(DEFAULT_OUTPUT_DIR / "signal_metrics.csv"),
        help="Path for per-signal/per-ticker metrics CSV output.",
    )
    parser.add_argument(
        "--show-rows",
        type=int,
        default=20,
        help="Number of prediction-vs-actual rows to print.",
    )
    args = parser.parse_args()

    prices = load_prices_from_database(
        tickers=args.tickers,
        start=args.start,
        end=args.end,
        table_name=args.table,
    )
    signals = generate_signal_package(prices)
    config = SignalEvaluationConfig(
        horizon_weeks=args.horizon_weeks,
        signal_threshold=args.threshold,
    )
    predictions = build_directional_predictions(prices, signals, config)
    evaluation = evaluate_directional_predictions(predictions)

    legacy_evaluation = evaluate_signal_package(
        prices,
        signals,
        config,
    )
    summary = summarize_evaluation(legacy_evaluation)

    print("\nSignal Direction Evaluation")
    print(f"Date range: {prices.index.min().date()} to {prices.index.max().date()}")
    print(f"Tickers: {len(prices.columns)}")
    print(f"Horizon weeks: {args.horizon_weeks}")
    print(f"Signal threshold: {args.threshold}")
    print()
    if predictions.empty:
        print("No predictions met the signal threshold.")
    else:
        preview_columns = [
            "signal_date",
            "outcome_date",
            "signal",
            "ticker",
            "signal_value",
            "predicted_direction",
            "future_return",
            "actual_direction",
            "correct",
        ]
        print("Prediction vs Actual Preview")
        print(predictions[preview_columns].tail(args.show_rows).to_string(index=False))
        print()

    print("Per-Signal Summary")
    print(summary.to_string(index=False))

    if not evaluation.empty:
        print("\nPer-Signal/Per-Ticker Direction Metrics")
        print(evaluation.to_string(index=False))

    output_csv = Path(args.output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output_csv, index=False)
    print(f"\nPrediction rows written to {output_csv}")

    metrics_csv = Path(args.metrics_csv)
    metrics_csv.parent.mkdir(parents=True, exist_ok=True)
    evaluation.to_csv(metrics_csv, index=False)
    print(f"Metrics written to {metrics_csv}")


if __name__ == "__main__":
    main()
