import unittest

import numpy as np
import pandas as pd

from ais.input.feature_store import build_feature_store_frames, compute_weekly_returns
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.pipeline import optimize_from_prices
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


class FeatureStoreTest(unittest.TestCase):
    def test_builds_feature_store_frames_from_prices(self):
        prices = _sample_prices()

        frames = build_feature_store_frames(prices, include_ml=False)

        self.assertFalse(frames.daily_returns.empty)
        self.assertFalse(frames.weekly_returns.empty)
        self.assertFalse(frames.signal_values.empty)
        self.assertFalse(frames.composite_signals.empty)
        self.assertFalse(frames.forecast_training_rows.empty)
        self.assertIn("composite_signal", frames.composite_signals.columns)
        self.assertIn("weekly_return", frames.weekly_returns.columns)
        self.assertNotIn("ml_refinement", set(frames.signal_values["signal_name"]))

    def test_computes_weekly_returns_on_signal_dates(self):
        prices = _sample_prices()

        weekly_returns, entry_dates, exit_dates = compute_weekly_returns(prices)

        self.assertEqual(list(weekly_returns.columns), list(prices.columns))
        self.assertEqual(len(weekly_returns), len(entry_dates))
        self.assertEqual(len(weekly_returns), len(exit_dates))
        self.assertTrue((exit_dates > entry_dates).all())

    def test_optimizer_accepts_precomputed_feature_store_values(self):
        prices = _sample_prices()
        frames = build_feature_store_frames(prices, include_ml=False)
        composite = _pivot(
            frames.composite_signals,
            value_column="composite_signal",
        )
        weekly_returns = _pivot(
            frames.weekly_returns,
            value_column="weekly_return",
        )

        result = optimize_from_prices(
            prices,
            config=RobustOptimizerConfig(
                constraints=OptimizerConstraints(
                    min_weight=-0.50,
                    max_weight=0.50,
                    gross_exposure=1.0,
                    respect_signal_direction=False,
                )
            ),
            forecast_config=WeeklyReturnForecastConfig(
                lookback_weeks=30,
                min_observations=8,
                shrinkage_weeks=8,
            ),
            covariance_lookback_weeks=30,
            weekly_risk_free_rate=0.001,
            include_ml=False,
            precomputed_composite_signals=composite,
            precomputed_weekly_returns=weekly_returns,
        )

        self.assertTrue(result.success)
        self.assertEqual(result.assets, ["SPY", "XLK", "TLT"])
        self.assertAlmostEqual(sum(result.weights), 0.0, places=6)
        self.assertTrue(np.isfinite(result.expected_returns).all())


def _sample_prices() -> pd.DataFrame:
    index = pd.bdate_range("2023-01-02", periods=220)
    step = np.arange(len(index), dtype=float)
    return pd.DataFrame(
        {
            "SPY": 100.0 + step * 0.08 + np.sin(step / 4.0),
            "XLK": 90.0 + step * 0.12 + np.cos(step / 5.0),
            "TLT": 110.0 - step * 0.04 + np.sin(step / 6.0),
        },
        index=index,
    )


def _pivot(rows: pd.DataFrame, value_column: str) -> pd.DataFrame:
    result = rows.pivot(index="signal_date", columns="ticker", values=value_column)
    result.index = pd.to_datetime(result.index)
    return result.sort_index()


if __name__ == "__main__":
    unittest.main()
