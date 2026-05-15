from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DatasetStatusRow:
    dataset: str
    rows: int
    tickers: int | None
    start: date | None
    end: date | None
    status: str


@dataclass(frozen=True)
class DataSnapshot:
    rows: list[DatasetStatusRow]
    price_rows: int
    price_tickers: int
    price_start: date | None
    price_end: date | None
    message: str

