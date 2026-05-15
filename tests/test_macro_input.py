import unittest

import pandas as pd

from ais.input.macro import (
    FredSeriesDefinition,
    build_macro_features,
)
from ais.signals.macro import compute_macro_sensitivity


class MacroInputTest(unittest.TestCase):
    def test_builds_macro_features_from_fred_observations(self):
        index = pd.date_range("2023-01-01", periods=14, freq="MS")
        observations = pd.DataFrame(
            {
                "CPIAUCSL": [100.0 + value for value in range(len(index))],
                "FEDFUNDS": [4.0 + value * 0.1 for value in range(len(index))],
            },
            index=index,
        )
        definitions = (
            FredSeriesDefinition(
                series_id="CPIAUCSL",
                feature_name="inflation",
                description="CPI",
                frequency="monthly",
                units="index",
                transform="pct_change_12m",
            ),
            FredSeriesDefinition(
                series_id="FEDFUNDS",
                feature_name="policy_rate",
                description="Fed funds",
                frequency="monthly",
                units="percent",
                transform="level",
            ),
        )

        features = build_macro_features(observations, definitions)

        self.assertIn("inflation", features)
        self.assertIn("policy_rate", features)
        self.assertAlmostEqual(features["policy_rate"].dropna().iloc[0], 4.0)
        self.assertAlmostEqual(features["inflation"].dropna().iloc[0], 0.12)

    def test_macro_signal_uses_provided_macro_data(self):
        index = pd.bdate_range("2023-01-02", periods=120)
        prices = pd.DataFrame(
            {
                "SPY": 100.0 + pd.Series(range(len(index)), index=index) * 0.1,
                "TLT": 100.0 - pd.Series(range(len(index)), index=index) * 0.05,
            },
            index=index,
        )
        macro = pd.DataFrame(
            {
                "growth": pd.Series(range(len(index)), index=index) / 100.0,
                "policy_rate": 5.0,
            },
            index=index,
        )

        signal = compute_macro_sensitivity(prices, macro_data=macro, window_weeks=4)

        self.assertEqual(signal.shape, prices.shape)
        self.assertTrue(((signal >= -1.0) & (signal <= 1.0)).all().all())


if __name__ == "__main__":
    unittest.main()
