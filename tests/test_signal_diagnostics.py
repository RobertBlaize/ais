import unittest

import pandas as pd

from ais.signals.diagnostics import (
    compute_signal_information_coefficient,
    compute_top_bottom_forward_returns,
    summarize_signal_diagnostics,
)


class SignalDiagnosticsTest(unittest.TestCase):
    def test_computes_top_bottom_spread_and_ic(self):
        index = pd.date_range("2024-01-05", periods=3, freq="W-FRI")
        signals = pd.DataFrame(
            {
                "A": [0.9, 0.8, 0.7],
                "B": [0.2, 0.1, 0.0],
                "C": [-0.1, -0.2, -0.3],
                "D": [-0.8, -0.7, -0.6],
            },
            index=index,
        )
        forward_returns = pd.DataFrame(
            {
                "A": [0.04, 0.03, 0.02],
                "B": [0.01, 0.01, 0.00],
                "C": [-0.01, -0.01, -0.01],
                "D": [-0.03, -0.02, -0.02],
            },
            index=index,
        )

        top_bottom = compute_top_bottom_forward_returns(
            signals,
            forward_returns,
            long_count=1,
            short_count=1,
        )
        ic = compute_signal_information_coefficient(signals, forward_returns)
        summary = summarize_signal_diagnostics(top_bottom, ic)

        self.assertEqual(len(top_bottom), 3)
        self.assertGreater(top_bottom["spread_return"].mean(), 0.0)
        self.assertGreater(ic.mean(), 0.0)
        self.assertEqual(summary["hit_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
