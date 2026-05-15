from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class BacktestRequest:
    start_date: date
    end_date: date
    universe: str
    initial_capital: float
    transaction_cost_bps: float
    min_history_weeks: int
    strategy: str
    rank_by: str
    long_count: int
    short_count: int
    weighting: str
    max_turnover: float | None
    stop_loss_pct: float | None
    exit_weekly: bool
    single_portfolio: bool


@dataclass(frozen=True)
class BacktestMetric:
    label: str
    value: str
    detail: str = ""


@dataclass(frozen=True)
class EquityPoint:
    date: date
    equity: float


@dataclass(frozen=True)
class WeightRow:
    ticker: str
    active_weight: float
    final_weight: float


@dataclass(frozen=True)
class BacktestViewResult:
    start_date: date
    end_date: date
    success: bool
    message: str
    metrics: list[BacktestMetric]
    equity_curve: list[EquityPoint]
    benchmark_curve: list[EquityPoint]
    weights: list[WeightRow]
