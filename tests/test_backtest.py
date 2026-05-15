import unittest

import numpy as np
import pandas as pd

from ais.backtest.engine import BacktestConfig, run_backtest
from ais.backtest.pipeline import (
    AISBacktestConfig,
    BacktestSchedule,
    apply_stop_loss_overlay,
    build_weekly_backtest_schedule,
    run_ais_backtest_from_prices,
)
from ais.portfolio.forecast import WeeklyReturnForecastConfig
from ais.portfolio.ranking import TopBottomConfig
from ais.portfolio.types import OptimizerConstraints, RobustOptimizerConfig


class BacktestTest(unittest.TestCase):
    def test_runs_native_backtest_with_weekly_targets(self):
        index = pd.bdate_range("2024-01-01", periods=20)
        prices = pd.DataFrame(
            {
                "SPY": np.linspace(100.0, 110.0, len(index)),
                "TLT": np.linspace(100.0, 95.0, len(index)),
            },
            index=index,
        )
        target_weights = pd.DataFrame(0.0, index=index, columns=prices.columns)
        rebalance_flags = pd.Series(False, index=index)
        target_weights.loc[index[0], ["SPY", "TLT"]] = [0.5, -0.5]
        target_weights.loc[index[4], :] = 0.0
        rebalance_flags.loc[[index[0], index[4]]] = True

        result = run_backtest(
            prices,
            target_weights,
            rebalance_flags,
            config=BacktestConfig(initial_capital=100000.0, transaction_cost_bps=1.0),
        )

        self.assertTrue(result.success)
        self.assertGreater(result.equity_curve[-1], 0.0)
        self.assertEqual(result.assets, ["SPY", "TLT"])
        self.assertAlmostEqual(sum(abs(weight) for weight in result.final_weights), 0.0)

    def test_builds_weekly_ais_schedule(self):
        prices = _sample_prices()
        config = _sample_ais_backtest_config()

        schedule = build_weekly_backtest_schedule(prices, config)

        self.assertEqual(schedule.target_weights.shape, prices.shape)
        self.assertTrue(schedule.rebalance_flags.any())

    def test_runs_ais_backtest_from_prices(self):
        prices = _sample_prices()
        config = _sample_ais_backtest_config()

        result = run_ais_backtest_from_prices(prices, config)

        self.assertTrue(result.success)
        self.assertGreater(result.equity_curve[-1], 0.0)
        self.assertEqual(result.assets, ["SPY", "XLK", "TLT"])
        self.assertGreater(result.average_gross_exposure, 0.0)
        self.assertEqual(len(result.last_active_weights), 3)

    def test_builds_top_bottom_schedule_without_weekly_exit(self):
        prices = _sample_prices()
        config = _sample_ais_backtest_config(
            strategy="top-bottom",
            top_bottom=TopBottomConfig(long_count=1, short_count=1, gross_exposure=1.0),
            exit_weekly=False,
        )

        schedule = build_weekly_backtest_schedule(prices, config)
        active_rows = schedule.target_weights.abs().sum(axis=1) > 0.0

        self.assertTrue(active_rows.any())
        self.assertEqual(
            int(schedule.rebalance_flags.sum()),
            int(active_rows.sum()),
        )

    def test_builds_top_bottom_schedule_with_weekly_exit(self):
        prices = _sample_prices()
        config = _sample_ais_backtest_config(
            strategy="top-bottom",
            top_bottom=TopBottomConfig(long_count=1, short_count=1, gross_exposure=1.0),
            exit_weekly=True,
        )

        schedule = build_weekly_backtest_schedule(prices, config)
        zero_rebalances = schedule.rebalance_flags & (schedule.target_weights.abs().sum(axis=1) == 0.0)

        self.assertTrue(zero_rebalances.any())

    def test_stop_loss_overlay_exits_position_until_next_rebalance(self):
        index = pd.bdate_range("2024-01-01", periods=8)
        prices = pd.DataFrame(
            {"SPY": [100.0, 99.0, 94.0, 93.0, 92.0, 101.0, 102.0, 103.0]},
            index=index,
        )
        target_weights = pd.DataFrame(0.0, index=index, columns=["SPY"])
        rebalance_flags = pd.Series(False, index=index)
        target_weights.loc[index[0], "SPY"] = 1.0
        target_weights.loc[index[5], "SPY"] = 1.0
        rebalance_flags.loc[[index[0], index[5]]] = True

        schedule = apply_stop_loss_overlay(
            prices,
            BacktestSchedule(target_weights, rebalance_flags),
            0.05,
        )

        self.assertTrue(bool(schedule.rebalance_flags.loc[index[2]]))
        self.assertEqual(float(schedule.target_weights.loc[index[2], "SPY"]), 0.0)
        self.assertEqual(float(schedule.target_weights.loc[index[5], "SPY"]), 1.0)


def _sample_prices() -> pd.DataFrame:
    index = pd.bdate_range("2023-01-02", periods=180)
    step = np.arange(len(index), dtype=float)
    return pd.DataFrame(
        {
            "SPY": 100.0 + step * 0.08 + np.sin(step / 4.0),
            "XLK": 90.0 + step * 0.12 + np.cos(step / 5.0),
            "TLT": 110.0 - step * 0.05 + np.sin(step / 6.0),
        },
        index=index,
    )


def _sample_ais_backtest_config(**overrides) -> AISBacktestConfig:
    config = AISBacktestConfig(
        execution=BacktestConfig(initial_capital=100000.0, transaction_cost_bps=1.0),
        optimizer=RobustOptimizerConfig(
            max_iterations=5000,
            constraints=OptimizerConstraints(
                min_weight=-0.50,
                max_weight=0.50,
                gross_exposure=1.0,
                respect_signal_direction=False,
            ),
        ),
        forecast=WeeklyReturnForecastConfig(
            lookback_weeks=20,
            min_observations=6,
            shrinkage_weeks=6,
        ),
        covariance_lookback_weeks=20,
        min_history_weeks=12,
        use_frontier=False,
        use_feature_store=False,
    )
    if not overrides:
        return config
    return AISBacktestConfig(**{**config.__dict__, **overrides})

if __name__ == "__main__":
    unittest.main()
