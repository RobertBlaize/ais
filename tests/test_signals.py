import unittest

import numpy as np
import pandas as pd

from ais.signals import (
    compute_momentum_signal,
    compute_trending_behavior,
    generate_signal_package,
    ml_refinement,
)


class SignalsTest(unittest.TestCase):
    def setUp(self):
        index = pd.bdate_range("2024-01-01", periods=180)
        base = np.linspace(100.0, 130.0, len(index))
        self.prices = pd.DataFrame(
            {
                "SPY": base,
                "XLK": base * 1.1 + np.sin(np.arange(len(index))),
                "XLF": base * 0.9 + np.cos(np.arange(len(index))),
            },
            index=index,
        )

    def test_individual_signals_preserve_shape(self):
        trend = compute_trending_behavior(self.prices)
        momentum = compute_momentum_signal(self.prices)

        self.assertEqual(trend.shape, self.prices.shape)
        self.assertEqual(momentum.shape, self.prices.shape)

    def test_generate_signal_package_contains_composite(self):
        signals = generate_signal_package(self.prices)

        self.assertIn("composite", signals)
        self.assertIn("ml_refinement", signals)
        self.assertEqual(signals["composite"].shape, self.prices.shape)

    def test_ml_refinement_uses_random_forest_and_preserves_shape(self):
        feature_map = {
            "trend": compute_trending_behavior(self.prices),
            "momentum": compute_momentum_signal(self.prices),
        }

        refined = ml_refinement(
            self.prices,
            feature_map,
            horizon_weeks=2,
            n_estimators=10,
            min_samples_leaf=2,
            random_state=7,
        )

        self.assertEqual(refined.shape, self.prices.shape)
        self.assertTrue(((refined >= -1.0) & (refined <= 1.0)).all().all())


if __name__ == "__main__":
    unittest.main()
