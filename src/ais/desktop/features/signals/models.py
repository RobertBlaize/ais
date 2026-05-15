from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SignalEvaluationRow:
    signal_name: str
    ticker: str
    trades: int
    accuracy: float
    precision_up: float
    recall_up: float
    precision_down: float
    recall_down: float
    information_coefficient: float
    avg_return_after_up_signal: float
    avg_return_after_down_signal: float
    true_positive: int
    false_positive: int
    false_negative: int
    true_negative: int


@dataclass(frozen=True)
class SignalPredictionRow:
    signal_name: str
    ticker: str
    signal_date: date
    outcome_date: date
    signal_value: float
    predicted_direction: str
    current_price: float
    future_price: float
    future_return: float
    actual_direction: str
    correct: bool


@dataclass(frozen=True)
class SignalEvaluationSnapshot:
    ticker: str
    horizon_weeks: int
    threshold: float
    rows: list[SignalEvaluationRow]
    predictions: list[SignalPredictionRow]
    prediction_count: int
    message: str = ""
