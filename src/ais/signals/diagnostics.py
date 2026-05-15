from __future__ import annotations

import pandas as pd


def compute_top_bottom_forward_returns(
    signals: pd.DataFrame,
    forward_returns: pd.DataFrame,
    long_count: int = 5,
    short_count: int = 5,
) -> pd.DataFrame:
    if long_count <= 0 or short_count <= 0:
        raise ValueError("long_count and short_count must be positive")

    aligned_signals, aligned_returns = signals.align(forward_returns, join="inner", axis=0)
    rows = []
    for signal_date, scores in aligned_signals.iterrows():
        outcomes = aligned_returns.loc[signal_date]
        paired = pd.concat([scores, outcomes], axis=1, keys=["signal", "return"]).dropna()
        if len(paired) < long_count + short_count:
            continue

        ranked = paired.sort_values("signal", ascending=False)
        long_return = float(ranked.head(long_count)["return"].mean())
        short_return = float(ranked.tail(short_count)["return"].mean())
        rows.append(
            {
                "signal_date": signal_date,
                "long_return": long_return,
                "short_return": short_return,
                "spread_return": long_return - short_return,
                "hit": long_return > short_return,
            }
        )

    if not rows:
        return pd.DataFrame(
            columns=["long_return", "short_return", "spread_return", "hit"],
            dtype=float,
        )
    return pd.DataFrame(rows).set_index("signal_date").sort_index()


def compute_signal_information_coefficient(
    signals: pd.DataFrame,
    forward_returns: pd.DataFrame,
    method: str = "spearman",
) -> pd.Series:
    aligned_signals, aligned_returns = signals.align(forward_returns, join="inner", axis=0)
    values: dict[pd.Timestamp, float] = {}
    for signal_date, scores in aligned_signals.iterrows():
        outcomes = aligned_returns.loc[signal_date]
        paired = pd.concat([scores, outcomes], axis=1, keys=["signal", "return"]).dropna()
        if len(paired) < 3:
            continue
        values[signal_date] = float(paired["signal"].corr(paired["return"], method=method))
    return pd.Series(values, name="information_coefficient").sort_index()


def summarize_signal_diagnostics(
    top_bottom_returns: pd.DataFrame,
    information_coefficient: pd.Series,
) -> dict[str, float]:
    mean_spread = 0.0 if top_bottom_returns.empty else float(top_bottom_returns["spread_return"].mean())
    hit_rate = 0.0 if top_bottom_returns.empty else float(top_bottom_returns["hit"].mean())
    mean_ic = 0.0 if information_coefficient.empty else float(information_coefficient.mean())
    return {
        "mean_spread_return": mean_spread,
        "hit_rate": hit_rate,
        "mean_information_coefficient": mean_ic,
    }
