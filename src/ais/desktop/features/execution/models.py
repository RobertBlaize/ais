from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ExecutionPlanRow:
    ticker: str
    side: str
    target_weight: float
    order_weight: float
    notional: float
    forecast: float
    signal: float
    status: str


@dataclass(frozen=True)
class MonitorRow:
    check: str
    value: str
    status: str


@dataclass(frozen=True)
class ExecutionSnapshot:
    as_of: date
    gross_exposure: float
    net_exposure: float
    estimated_turnover: float
    rows: list[ExecutionPlanRow]
    monitors: list[MonitorRow]
    message: str

