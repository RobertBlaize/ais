from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ForecastRow:
    ticker: str
    signal: float
    expected_weekly_return: float
    annualized_return: float
    uncertainty: float
    training_observations: int
    direction: str


@dataclass(frozen=True)
class ForecastSnapshot:
    as_of: date
    target_start: date
    target_end: date
    rows: list[ForecastRow]
    message: str
