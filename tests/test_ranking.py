import unittest

import pandas as pd

from ais.portfolio.ranking import TopBottomConfig, build_top_bottom_weights


class RankingPortfolioTest(unittest.TestCase):
    def test_builds_equal_weight_top_bottom_book(self):
        scores = pd.Series(
            {
                "SPY": 0.8,
                "XLK": 0.6,
                "XLF": 0.2,
                "TLT": -0.3,
                "XLY": -0.7,
            }
        )

        weights = build_top_bottom_weights(
            scores,
            TopBottomConfig(long_count=2, short_count=2, gross_exposure=1.0),
        )

        self.assertAlmostEqual(weights["SPY"], 0.25)
        self.assertAlmostEqual(weights["XLK"], 0.25)
        self.assertAlmostEqual(weights["TLT"], -0.25)
        self.assertAlmostEqual(weights["XLY"], -0.25)
        self.assertAlmostEqual(weights["XLF"], 0.0)
        self.assertAlmostEqual(weights.sum(), 0.0)
        self.assertAlmostEqual(weights.abs().sum(), 1.0)

    def test_inverse_vol_weights_lower_vol_assets_more(self):
        scores = pd.Series({"A": 0.9, "B": 0.8, "C": -0.1, "D": -0.6})
        volatility = pd.Series({"A": 0.10, "B": 0.20, "C": 0.20, "D": 0.10})

        weights = build_top_bottom_weights(
            scores,
            TopBottomConfig(
                long_count=2,
                short_count=2,
                gross_exposure=1.0,
                weighting="inverse-vol",
            ),
            volatility=volatility,
        )

        self.assertGreater(weights["A"], weights["B"])
        self.assertGreater(abs(weights["D"]), abs(weights["C"]))
        self.assertAlmostEqual(weights.abs().sum(), 1.0)

    def test_min_signal_spread_can_skip_trade(self):
        scores = pd.Series({"A": 0.12, "B": 0.11, "C": 0.10, "D": 0.09})

        weights = build_top_bottom_weights(
            scores,
            TopBottomConfig(
                long_count=1,
                short_count=1,
                gross_exposure=1.0,
                min_signal_spread=0.10,
            ),
        )

        self.assertAlmostEqual(weights.abs().sum(), 0.0)


if __name__ == "__main__":
    unittest.main()

