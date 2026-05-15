import unittest

import numpy as np
import pandas as pd

from ais.portfolio import optimize_robust_portfolio
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.pipeline import optimize_frontier_from_prices, optimize_from_prices
from ais.portfolio.risk_free import estimate_weekly_risk_free_rate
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
                "TLT": np.linspace(110.0, 90.0, len(index))
                + np.cos(np.arange(len(index))) * 2.0,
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
        forecast_config = WeeklyReturnForecastConfig(
            lookback_weeks=30,
            min_observations=8,
            shrinkage_weeks=8,
        )
        result = optimize_from_prices(
            prices,
            config=config,
            forecast_config=forecast_config,
            covariance_lookback_weeks=30,
            weekly_risk_free_rate=0.001,
        )

        self.assertTrue(result.success)
        self.assertEqual(result.assets, ["SPY", "XLK", "TLT"])
        self.assertAlmostEqual(sum(result.weights), 0.0, places=6)
        self.assertAlmostEqual(sum(abs(weight) for weight in result.weights), 1.0, places=6)
        self.assertGreater(result.weekly_risk_free_rate, 0.0)
        self.assertAlmostEqual(
            result.expected_weekly_portfolio_return,
            result.expected_weekly_alpha + result.weekly_risk_free_rate,
            places=12,
        )
        self.assertGreater(result.annualized_risk_free_rate, result.weekly_risk_free_rate)
        self.assertGreater(result.annualized_volatility, result.portfolio_volatility)
        self.assertAlmostEqual(
            result.annualized_expected_portfolio_return,
            (1.0 + result.expected_weekly_portfolio_return) ** 52 - 1.0,
            places=12,
        )

    def test_selects_frontier_portfolio_from_prices(self):
        index = pd.bdate_range("2024-01-01", periods=180)
        base = np.linspace(100.0, 130.0, len(index))
        prices = pd.DataFrame(
            {
                "SPY": base,
                "XLK": base * 1.1 + np.sin(np.arange(len(index))),
                "TLT": np.linspace(110.0, 90.0, len(index))
                + np.cos(np.arange(len(index))) * 2.0,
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
        forecast_config = WeeklyReturnForecastConfig(
            lookback_weeks=30,
            min_observations=8,
            shrinkage_weeks=8,
        )

        result = optimize_frontier_from_prices(
            prices,
            config=config,
            forecast_config=forecast_config,
            covariance_lookback_weeks=30,
            risk_aversion_grid=[0.5, 1.0, 2.0],
            weekly_risk_free_rate=0.001,
        )

        self.assertTrue(result.selected.success)
        self.assertEqual(len(result.frontier), 3)
        self.assertIn(result.selected_risk_aversion, [0.5, 1.0, 2.0])
        self.assertGreater(result.selected.weekly_risk_free_rate, 0.0)
        self.assertAlmostEqual(sum(result.selected.weights), 0.0, places=6)
        self.assertAlmostEqual(
            sum(abs(weight) for weight in result.selected.weights),
            1.0,
            places=6,
        )

    def test_estimates_weekly_risk_free_rate_from_proxy_assets(self):
        index = pd.bdate_range("2024-01-01", periods=40)
        weekly_growth = 1.0008 ** (np.arange(len(index)) / 5.0)
        prices = pd.DataFrame(
            {
                "SGOV": 100.0 * weekly_growth,
                "BIL": 101.0 * weekly_growth,
                "SPY": np.linspace(100.0, 110.0, len(index)),
            },
            index=index,
        )

        weekly_rate = estimate_weekly_risk_free_rate(prices, lookback_weeks=4)

        self.assertGreater(weekly_rate, 0.0)


if __name__ == "__main__":
    unittest.main()
