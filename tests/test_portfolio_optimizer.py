import unittest

import numpy as np
import pandas as pd

from ais.portfolio import optimize_robust_portfolio
from ais.portfolio.pipeline import optimize_from_prices
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


class PortfolioOptimizerTest(unittest.TestCase):
    def test_optimizes_long_short_weights_with_cpp_binding(self):
        result = optimize_robust_portfolio(
            assets=["SPY", "XLK", "TLT"],
            expected_returns=[0.07, -0.09, 0.035],
            covariance_matrix=[
                [0.04, 0.035, -0.004],
                [0.035, 0.0625, -0.006],
                [-0.004, -0.006, 0.0225],
            ],
            uncertainty=[0.03, 0.05, 0.02],
            config=RobustOptimizerConfig(
                constraints=OptimizerConstraints(
                    min_weight=-0.50,
                    max_weight=0.50,
                    gross_exposure=1.0,
                )
            ),
        )

        self.assertTrue(result.success)
        self.assertAlmostEqual(sum(result.weights), 0.0, places=6)
        self.assertGreater(max(result.weights), 0.0)
        self.assertLess(min(result.weights), 0.0)
        self.assertAlmostEqual(sum(abs(weight) for weight in result.weights), 1.0, places=6)
        self.assertGreaterEqual(result.weights[0], 0.0)
        self.assertLessEqual(result.weights[1], 0.0)
        self.assertGreaterEqual(result.weights[2], 0.0)
        self.assertEqual(result.assets, ["SPY", "XLK", "TLT"])

    def test_optimizes_from_prices(self):
        index = pd.bdate_range("2024-01-01", periods=180)
        base = np.linspace(100.0, 130.0, len(index))
        prices = pd.DataFrame(
            {
                "SPY": base,
                "XLK": base * 1.1 + np.sin(np.arange(len(index))),
                "TLT": 100.0 + np.cos(np.arange(len(index))) * 2.0,
            },
            index=index,
        )

        config = RobustOptimizerConfig(
            constraints=OptimizerConstraints(
                min_weight=-0.50,
                max_weight=0.50,
                gross_exposure=1.0,
            )
        )
        result = optimize_from_prices(prices, config=config, covariance_lookback_days=60)

        self.assertTrue(result.success)
        self.assertEqual(result.assets, ["SPY", "XLK", "TLT"])
        self.assertAlmostEqual(sum(result.weights), 0.0, places=6)
        self.assertAlmostEqual(sum(abs(weight) for weight in result.weights), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
