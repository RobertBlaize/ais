from __future__ import annotations

import argparse

from ais.input.macro import refresh_macro_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and store FRED macro data.")
    parser.add_argument("--start", help="Start date, YYYY-MM-DD.")
    parser.add_argument("--end", help="End date, YYYY-MM-DD.")
    args = parser.parse_args()

    result = refresh_macro_data(start=args.start, end=args.end)
    print("Macro data refreshed")
    print(f"Observation rows: {result.observation_rows:,}")
    print(f"Feature rows:     {result.feature_rows:,}")


if __name__ == "__main__":
    main()
