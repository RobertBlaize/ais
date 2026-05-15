import unittest

import numpy as np
import pandas as pd

from ais.signals.evaluation import (
    SignalEvaluationConfig,
    WalkForwardMLConfig,
    build_directional_predictions,
    build_walk_forward_directional_predictions,
    evaluate_directional_predictions,
    evaluate_signal_package,
    summarize_evaluation,
)


class SignalEvaluationTest(unittest.TestCase):
    def test_evaluates_directional_signal_metrics(self):
        index = pd.bdate_range("2024-01-01", periods=40)
        prices = pd.DataFrame(
            {
                "SPY": np.linspace(100.0, 120.0, len(index)),
                "TLT": np.linspace(100.0, 90.0, len(index)),
            },
            index=index,
        )
        signals = {
            "simple": pd.DataFrame(
                {
                    "SPY": 1.0,
                    "TLT": -1.0,
                },
                index=index,
            )
        }

        evaluation = evaluate_signal_package(
            prices,
            signals,
            SignalEvaluationConfig(horizon_weeks=1, signal_threshold=0.25),
        )
        summary = summarize_evaluation(evaluation)

        self.assertEqual(set(evaluation["ticker"]), {"SPY", "TLT"})
        self.assertEqual(float(summary.loc[0, "accuracy"]), 1.0)
        self.assertGreater(float(summary.loc[0, "trades"]), 0.0)

    def test_builds_prediction_vs_actual_rows(self):
        index = pd.bdate_range("2024-01-01", periods=20)
        prices = pd.DataFrame(
            {
                "SPY": np.linspace(100.0, 110.0, len(index)),
                "TLT": np.linspace(100.0, 95.0, len(index)),
            },
            index=index,
        )
        signals = {
            "simple": pd.DataFrame(
                {
                    "SPY": 1.0,
                    "TLT": -1.0,
                },
                index=index,
            )
        }

        predictions = build_directional_predictions(
            prices,
            signals,
            SignalEvaluationConfig(horizon_weeks=1, signal_threshold=0.25),
        )
        metrics = evaluate_directional_predictions(predictions)

        self.assertIn("predicted_direction", predictions.columns)
        self.assertIn("actual_direction", predictions.columns)
        self.assertTrue(predictions["correct"].all())
        self.assertEqual(float(metrics["accuracy"].mean()), 1.0)

    def test_builds_walk_forward_ml_prediction_rows(self):
        index = pd.bdate_range("2024-01-01", periods=80)
        prices = pd.DataFrame(
            {
                "SPY": np.linspace(100.0, 120.0, len(index))
                + np.sin(np.arange(len(index))),
            },
            index=index,
        )
        signal = pd.DataFrame(
            {"SPY": np.sin(np.arange(len(index)) / 6.0)},
            index=index,
        )
        signals = {"simple": signal}

        predictions = build_walk_forward_directional_predictions(
            prices,
            signals,
            SignalEvaluationConfig(horizon_weeks=1, signal_threshold=0.0),
            WalkForwardMLConfig(
                min_train_observations=12,
                train_window_days=30,
                refit_every_days=5,
                n_estimators=5,
                min_samples_leaf=1,
            ),
        )

        self.assertIn("ml_refinement", set(predictions["signal"]))
        self.assertIn("composite", set(predictions["signal"]))
        self.assertFalse(predictions.empty)


if __name__ == "__main__":
    unittest.main()
