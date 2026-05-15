from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ais.signals.utils import TRADING_DAYS_PER_WEEK, normalize_signal, validate_prices


@dataclass(frozen=True)
class SignalEvaluationConfig:
    horizon_weeks: int = 4
    signal_threshold: float = 0.25


@dataclass(frozen=True)
class WalkForwardMLConfig:
    min_train_observations: int = 252
    train_window_days: int = 756
    refit_every_days: int = 60
    n_estimators: int = 80
    min_samples_leaf: int = 5
    random_state: int = 42


def build_directional_predictions(
    prices: pd.DataFrame,
    signals: dict[str, pd.DataFrame],
    config: SignalEvaluationConfig | None = None,
) -> pd.DataFrame:
    cfg = config or SignalEvaluationConfig()
    if cfg.horizon_weeks <= 0:
        raise ValueError("horizon_weeks must be positive")
    if cfg.signal_threshold < 0:
        raise ValueError("signal_threshold cannot be negative")

    data = validate_prices(prices)
    horizon = cfg.horizon_weeks * TRADING_DAYS_PER_WEEK
    future_prices = data.shift(-horizon)
    future_returns = data.pct_change(periods=horizon, fill_method=None).shift(-horizon)

    rows: list[dict[str, Any]] = []
    for signal_name, signal_values in signals.items():
        aligned_signal = signal_values.reindex(data.index).reindex(columns=data.columns)

        for ticker in data.columns:
            paired = pd.DataFrame(
                {
                    "signal_value": aligned_signal[ticker],
                    "current_price": data[ticker],
                    "future_price": future_prices[ticker],
                    "future_return": future_returns[ticker],
                }
            ).replace([np.inf, -np.inf], np.nan)
            paired = paired.dropna()
            paired = paired.loc[paired["signal_value"].abs() >= cfg.signal_threshold]

            for signal_date, row in paired.iterrows():
                predicted_direction = "up" if row["signal_value"] > 0.0 else "down"
                actual_direction = "up" if row["future_return"] > 0.0 else "down"
                rows.append(
                    {
                        "signal": signal_name,
                        "ticker": ticker,
                        "signal_date": signal_date.date().isoformat(),
                        "outcome_date": data.index[
                            data.index.get_loc(signal_date) + horizon
                        ].date().isoformat(),
                        "signal_value": float(row["signal_value"]),
                        "predicted_direction": predicted_direction,
                        "current_price": float(row["current_price"]),
                        "future_price": float(row["future_price"]),
                        "future_return": float(row["future_return"]),
                        "actual_direction": actual_direction,
                        "correct": predicted_direction == actual_direction,
                    }
                )

    return pd.DataFrame(rows)


def build_walk_forward_signal_package(
    prices: pd.DataFrame,
    signals: dict[str, pd.DataFrame],
    config: SignalEvaluationConfig | None = None,
    ml_config: WalkForwardMLConfig | None = None,
) -> dict[str, pd.DataFrame]:
    components = {
        name: values
        for name, values in signals.items()
        if name not in {"composite", "ml_refinement"}
    }
    if not components:
        raise ValueError("at least one non-composite signal is required")

    refined = walk_forward_ml_refinement(prices, components, config, ml_config)
    package = {**components, "ml_refinement": refined}

    component_values = list(package.values())
    composite = component_values[0].copy()
    for component in component_values[1:]:
        composite = composite.add(component, fill_value=0.0)
    composite /= len(component_values)
    package["composite"] = normalize_signal(composite)
    return package


def build_walk_forward_directional_predictions(
    prices: pd.DataFrame,
    signals: dict[str, pd.DataFrame],
    config: SignalEvaluationConfig | None = None,
    ml_config: WalkForwardMLConfig | None = None,
) -> pd.DataFrame:
    package = build_walk_forward_signal_package(prices, signals, config, ml_config)
    return build_directional_predictions(prices, package, config)


def walk_forward_ml_refinement(
    prices: pd.DataFrame,
    feature_map: dict[str, pd.DataFrame],
    config: SignalEvaluationConfig | None = None,
    ml_config: WalkForwardMLConfig | None = None,
) -> pd.DataFrame:
    cfg = config or SignalEvaluationConfig()
    ml_cfg = ml_config or WalkForwardMLConfig()
    _validate_walk_forward_config(cfg, ml_cfg)

    data = validate_prices(prices)
    horizon = cfg.horizon_weeks * TRADING_DAYS_PER_WEEK
    future_returns = data.pct_change(periods=horizon, fill_method=None).shift(-horizon)

    stacked_features = pd.concat(feature_map, axis=1)
    stacked_features = stacked_features.reindex(data.index).ffill()
    stacked_features = stacked_features.replace([np.inf, -np.inf], np.nan)

    raw_predictions = pd.DataFrame(np.nan, index=data.index, columns=data.columns)
    for ticker in data.columns:
        try:
            x_full = stacked_features.xs(ticker, axis=1, level=1)
        except KeyError:
            continue

        x_full = x_full.reindex(data.index).astype(float)
        target = future_returns[ticker].astype(float)
        position = horizon
        prediction_end = max(horizon, len(data) - horizon)
        while position < prediction_end:
            block_end = min(position + ml_cfg.refit_every_days, prediction_end)
            train_end_position = position - horizon
            train_start_position = _train_start_position(train_end_position, ml_cfg)
            training = _training_frame(
                x_full.iloc[train_start_position : train_end_position + 1],
                target.iloc[train_start_position : train_end_position + 1],
            )
            if len(training) < ml_cfg.min_train_observations:
                position = block_end
                continue

            model = RandomForestRegressor(
                n_estimators=ml_cfg.n_estimators,
                min_samples_leaf=ml_cfg.min_samples_leaf,
                random_state=ml_cfg.random_state,
                n_jobs=-1,
            )
            model.fit(
                training.drop(columns=["target"]).values,
                training["target"].values,
            )

            block_features = x_full.iloc[position:block_end].replace(
                [np.inf, -np.inf],
                np.nan,
            ).dropna()
            if not block_features.empty:
                raw_predictions.loc[block_features.index, ticker] = model.predict(
                    block_features.values
                )
            position = block_end

    scale = raw_predictions.abs().rolling(horizon, min_periods=1).median()
    refined = raw_predictions.divide(scale.replace(0.0, np.nan)).clip(-1.0, 1.0)
    return refined.fillna(0.0)


def evaluate_signal_package(
    prices: pd.DataFrame,
    signals: dict[str, pd.DataFrame],
    config: SignalEvaluationConfig | None = None,
) -> pd.DataFrame:
    cfg = config or SignalEvaluationConfig()
    if cfg.horizon_weeks <= 0:
        raise ValueError("horizon_weeks must be positive")
    if cfg.signal_threshold < 0:
        raise ValueError("signal_threshold cannot be negative")

    data = validate_prices(prices)
    horizon = cfg.horizon_weeks * TRADING_DAYS_PER_WEEK
    future_returns = data.pct_change(periods=horizon, fill_method=None).shift(-horizon)

    rows: list[dict[str, Any]] = []
    for signal_name, signal_values in signals.items():
        aligned_signal = signal_values.reindex(data.index).reindex(columns=data.columns)

        for ticker in data.columns:
            rows.append(
                _evaluate_one_series(
                    signal_name=signal_name,
                    ticker=ticker,
                    signal=aligned_signal[ticker],
                    future_return=future_returns[ticker],
                    threshold=cfg.signal_threshold,
                )
            )

    return pd.DataFrame(rows)


def evaluate_directional_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    if predictions.empty:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for (signal_name, ticker), group in predictions.groupby(["signal", "ticker"]):
        pred_up = group["predicted_direction"] == "up"
        actual_up = group["actual_direction"] == "up"

        true_positive = int((pred_up & actual_up).sum())
        false_positive = int((pred_up & ~actual_up).sum())
        false_negative = int((~pred_up & actual_up).sum())
        true_negative = int((~pred_up & ~actual_up).sum())
        trade_count = int(len(group))

        rows.append(
            {
                "signal": signal_name,
                "ticker": ticker,
                "trades": trade_count,
                "accuracy": _safe_divide(true_positive + true_negative, trade_count),
                "precision_up": _safe_divide(
                    true_positive, true_positive + false_positive
                ),
                "recall_up": _safe_divide(true_positive, true_positive + false_negative),
                "precision_down": _safe_divide(
                    true_negative, true_negative + false_negative
                ),
                "recall_down": _safe_divide(
                    true_negative, true_negative + false_positive
                ),
                "information_coefficient": _correlation(
                    group["signal_value"], group["future_return"]
                ),
                "avg_return_after_up_signal": _mean_or_nan(
                    group.loc[pred_up, "future_return"]
                ),
                "avg_return_after_down_signal": _mean_or_nan(
                    group.loc[~pred_up, "future_return"]
                ),
                "true_positive": true_positive,
                "false_positive": false_positive,
                "false_negative": false_negative,
                "true_negative": true_negative,
            }
        )

    return pd.DataFrame(rows)


def _evaluate_one_series(
    signal_name: str,
    ticker: str,
    signal: pd.Series,
    future_return: pd.Series,
    threshold: float,
) -> dict[str, Any]:
    paired = pd.DataFrame(
        {
            "signal": signal,
            "future_return": future_return,
        }
    ).replace([np.inf, -np.inf], np.nan)
    paired = paired.dropna()

    trade_mask = paired["signal"].abs() >= threshold
    traded = paired.loc[trade_mask]
    pred_up = traded["signal"] > 0.0
    actual_up = traded["future_return"] > 0.0

    true_positive = int((pred_up & actual_up).sum())
    false_positive = int((pred_up & ~actual_up).sum())
    false_negative = int((~pred_up & actual_up).sum())
    true_negative = int((~pred_up & ~actual_up).sum())
    trade_count = int(len(traded))

    positive_signal_returns = traded.loc[pred_up, "future_return"]
    negative_signal_returns = traded.loc[~pred_up, "future_return"]

    return {
        "signal": signal_name,
        "ticker": ticker,
        "observations": int(len(paired)),
        "trades": trade_count,
        "coverage": _safe_divide(trade_count, len(paired)),
        "accuracy": _safe_divide(true_positive + true_negative, trade_count),
        "precision_up": _safe_divide(true_positive, true_positive + false_positive),
        "recall_up": _safe_divide(true_positive, true_positive + false_negative),
        "precision_down": _safe_divide(true_negative, true_negative + false_negative),
        "recall_down": _safe_divide(true_negative, true_negative + false_positive),
        "information_coefficient": _correlation(paired["signal"], paired["future_return"]),
        "avg_return_after_up_signal": _mean_or_nan(positive_signal_returns),
        "avg_return_after_down_signal": _mean_or_nan(negative_signal_returns),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "true_negative": true_negative,
    }


def summarize_evaluation(evaluation: pd.DataFrame) -> pd.DataFrame:
    if evaluation.empty:
        return evaluation

    numeric_columns = [
        "observations",
        "trades",
        "coverage",
        "accuracy",
        "precision_up",
        "recall_up",
        "precision_down",
        "recall_down",
        "information_coefficient",
        "avg_return_after_up_signal",
        "avg_return_after_down_signal",
    ]
    return (
        evaluation.groupby("signal", as_index=False)[numeric_columns]
        .mean(numeric_only=True)
        .sort_values("information_coefficient", ascending=False)
    )


def _safe_divide(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return math.nan
    return numerator / denominator


def _correlation(left: pd.Series, right: pd.Series) -> float:
    if len(left) < 2 or left.std() == 0.0 or right.std() == 0.0:
        return math.nan
    return float(left.corr(right))


def _mean_or_nan(values: pd.Series) -> float:
    if values.empty:
        return math.nan
    return float(values.mean())


def _validate_walk_forward_config(
    config: SignalEvaluationConfig,
    ml_config: WalkForwardMLConfig,
) -> None:
    if config.horizon_weeks <= 0:
        raise ValueError("horizon_weeks must be positive")
    if config.signal_threshold < 0:
        raise ValueError("signal_threshold cannot be negative")
    if ml_config.min_train_observations <= 0:
        raise ValueError("min_train_observations must be positive")
    if ml_config.train_window_days < 0:
        raise ValueError("train_window_days cannot be negative")
    if ml_config.refit_every_days <= 0:
        raise ValueError("refit_every_days must be positive")
    if ml_config.n_estimators <= 0:
        raise ValueError("n_estimators must be positive")
    if ml_config.min_samples_leaf <= 0:
        raise ValueError("min_samples_leaf must be positive")


def _train_start_position(
    train_end_position: int,
    ml_config: WalkForwardMLConfig,
) -> int:
    if ml_config.train_window_days == 0:
        return 0
    return max(0, train_end_position - ml_config.train_window_days + 1)


def _training_frame(features: pd.DataFrame, target: pd.Series) -> pd.DataFrame:
    training = features.copy()
    training["target"] = target
    return training.replace([np.inf, -np.inf], np.nan).dropna()
