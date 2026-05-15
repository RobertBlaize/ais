from __future__ import annotations

import argparse

from ais.input.feature_store import refresh_feature_store


def main() -> None:
    parser = argparse.ArgumentParser(description="Build AIS derived feature-store tables.")
    parser.add_argument("--start", help="Start date, YYYY-MM-DD.")
    parser.add_argument("--end", help="End date, YYYY-MM-DD.")
    parser.add_argument("--table", default="daily_bars", help="Database price table.")
    parser.add_argument("--ticker", nargs="+", help="Optional ticker subset.")
    parser.add_argument("--include-ml", action="store_true", help="Include random-forest signal refinement.")
    args = parser.parse_args()

    frames = refresh_feature_store(
        tickers=args.ticker,
        start=args.start,
        end=args.end,
        include_ml=args.include_ml,
        price_table=args.table,
    )

    print("Feature store refreshed")
    print(f"Daily returns:          {len(frames.daily_returns):,}")
    print(f"Weekly returns:         {len(frames.weekly_returns):,}")
    print(f"Signal values:          {len(frames.signal_values):,}")
    print(f"Composite signals:      {len(frames.composite_signals):,}")
    print(f"Forecast training rows: {len(frames.forecast_training_rows):,}")


if __name__ == "__main__":
    main()
