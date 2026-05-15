from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd
from psycopg import errors

from ais.input.macro import load_macro_features_from_database
from ais.input.prices import load_prices_from_database
from ais.input.update_database import get_connection
from ais.signals.package import generate_signal_package
from ais.signals.utils import validate_prices


FEATURE_VERSION = "v1"


@dataclass(frozen=True)
class FeatureStoreFrames:
    daily_returns: pd.DataFrame
    weekly_returns: pd.DataFrame
    active_weekly_returns: pd.DataFrame
    signal_values: pd.DataFrame
    composite_signals: pd.DataFrame
    forecast_training_rows: pd.DataFrame


def create_feature_store_tables() -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_asset_returns (
                    ticker TEXT NOT NULL,
                    return_date DATE NOT NULL,
                    daily_return DOUBLE PRECISION NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (ticker, return_date, feature_version)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS weekly_asset_returns (
                    ticker TEXT NOT NULL,
                    signal_date DATE NOT NULL,
                    entry_date DATE NOT NULL,
                    exit_date DATE NOT NULL,
                    weekly_return DOUBLE PRECISION NOT NULL,
                    active_weekly_return DOUBLE PRECISION NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (ticker, signal_date, feature_version)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS asset_signal_values (
                    ticker TEXT NOT NULL,
                    signal_date DATE NOT NULL,
                    signal_name TEXT NOT NULL,
                    signal_value DOUBLE PRECISION NOT NULL,
                    include_ml BOOLEAN NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (
                        ticker,
                        signal_date,
                        signal_name,
                        include_ml,
                        feature_version
                    )
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS composite_signal_values (
                    ticker TEXT NOT NULL,
                    signal_date DATE NOT NULL,
                    composite_signal DOUBLE PRECISION NOT NULL,
                    include_ml BOOLEAN NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (ticker, signal_date, include_ml, feature_version)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS forecast_training_rows (
                    ticker TEXT NOT NULL,
                    signal_date DATE NOT NULL,
                    composite_signal DOUBLE PRECISION NOT NULL,
                    weekly_return DOUBLE PRECISION NOT NULL,
                    active_weekly_return DOUBLE PRECISION NOT NULL,
                    include_ml BOOLEAN NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (ticker, signal_date, include_ml, feature_version)
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_weekly_asset_returns_signal_date
                ON weekly_asset_returns (signal_date)
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_asset_signal_values_signal_date
                ON asset_signal_values (signal_date)
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_composite_signal_values_signal_date
                ON composite_signal_values (signal_date)
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_forecast_training_rows_signal_date
                ON forecast_training_rows (signal_date)
                """
            )


def refresh_feature_store(
    tickers: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    include_ml: bool = False,
    price_table: str = "daily_bars",
    feature_version: str = FEATURE_VERSION,
) -> FeatureStoreFrames:
    create_feature_store_tables()
    prices = load_prices_from_database(
        tickers=tickers,
        start=start,
        end=end,
        table_name=price_table,
    )
    macro_data = load_macro_features_from_database(start=start, end=end)
    frames = build_feature_store_frames(
        prices,
        macro_data=macro_data,
        include_ml=include_ml,
        feature_version=feature_version,
    )
    upsert_feature_store_frames(frames, include_ml=include_ml, feature_version=feature_version)
    return frames


def build_feature_store_frames(
    prices: pd.DataFrame,
    macro_data: pd.DataFrame | None = None,
    include_ml: bool = False,
    feature_version: str = FEATURE_VERSION,
) -> FeatureStoreFrames:
    data = validate_prices(prices)
    daily_returns = data.pct_change(fill_method=None).dropna(how="all")
    weekly_returns, entry_dates, exit_dates = compute_weekly_returns(data)
    active_weekly_returns = weekly_returns.sub(weekly_returns.median(axis=1), axis=0)

    signals = generate_signal_package(data, macro_data=macro_data, include_ml=include_ml)
    signal_values = _signals_to_rows(
        {name: frame for name, frame in signals.items() if name != "composite"},
        include_ml=include_ml,
        feature_version=feature_version,
    )
    composite_signals = _composite_to_rows(
        signals["composite"],
        include_ml=include_ml,
        feature_version=feature_version,
    )
    forecast_training_rows = _forecast_training_to_rows(
        signals["composite"],
        weekly_returns,
        active_weekly_returns,
        include_ml=include_ml,
        feature_version=feature_version,
    )

    weekly_returns = _weekly_to_rows(
        weekly_returns,
        active_weekly_returns,
        entry_dates,
        exit_dates,
        feature_version=feature_version,
    )
    daily_returns = _wide_to_rows(
        daily_returns,
        date_column="return_date",
        value_name="daily_return",
        feature_version=feature_version,
    )

    return FeatureStoreFrames(
        daily_returns=daily_returns,
        weekly_returns=weekly_returns,
        active_weekly_returns=active_weekly_returns,
        signal_values=signal_values,
        composite_signals=composite_signals,
        forecast_training_rows=forecast_training_rows,
    )


def compute_weekly_returns(
    prices: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    data = validate_prices(prices)
    rows: list[pd.Series] = []
    signal_dates: list[pd.Timestamp] = []
    entry_dates: list[pd.Timestamp] = []
    exit_dates: list[pd.Timestamp] = []

    week_boundaries = [
        (frame.index[0], frame.index[-1])
        for _, frame in data.groupby(data.index.to_period("W-FRI"))
        if not frame.empty
    ]
    for index in range(1, len(week_boundaries)):
        signal_date = week_boundaries[index - 1][1]
        entry_date, exit_date = week_boundaries[index]
        weekly_return = data.loc[exit_date].divide(data.loc[entry_date]).subtract(1.0)
        rows.append(weekly_return)
        signal_dates.append(signal_date)
        entry_dates.append(entry_date)
        exit_dates.append(exit_date)

    weekly = pd.DataFrame(rows, index=pd.DatetimeIndex(signal_dates), columns=data.columns)
    return (
        weekly,
        pd.Series(entry_dates, index=weekly.index, name="entry_date"),
        pd.Series(exit_dates, index=weekly.index, name="exit_date"),
    )


def upsert_feature_store_frames(
    frames: FeatureStoreFrames,
    include_ml: bool,
    feature_version: str = FEATURE_VERSION,
) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            _executemany(
                cur,
                """
                INSERT INTO daily_asset_returns (
                    ticker,
                    return_date,
                    daily_return,
                    feature_version
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (ticker, return_date, feature_version)
                DO UPDATE SET
                    daily_return = EXCLUDED.daily_return,
                    updated_at = NOW()
                """,
                frames.daily_returns.itertuples(index=False, name=None),
            )
            _executemany(
                cur,
                """
                INSERT INTO weekly_asset_returns (
                    ticker,
                    signal_date,
                    entry_date,
                    exit_date,
                    weekly_return,
                    active_weekly_return,
                    feature_version
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ticker, signal_date, feature_version)
                DO UPDATE SET
                    entry_date = EXCLUDED.entry_date,
                    exit_date = EXCLUDED.exit_date,
                    weekly_return = EXCLUDED.weekly_return,
                    active_weekly_return = EXCLUDED.active_weekly_return,
                    updated_at = NOW()
                """,
                frames.weekly_returns.itertuples(index=False, name=None),
            )
            _executemany(
                cur,
                """
                INSERT INTO asset_signal_values (
                    ticker,
                    signal_date,
                    signal_name,
                    signal_value,
                    include_ml,
                    feature_version
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (
                    ticker,
                    signal_date,
                    signal_name,
                    include_ml,
                    feature_version
                )
                DO UPDATE SET
                    signal_value = EXCLUDED.signal_value,
                    updated_at = NOW()
                """,
                frames.signal_values.itertuples(index=False, name=None),
            )
            _executemany(
                cur,
                """
                INSERT INTO composite_signal_values (
                    ticker,
                    signal_date,
                    composite_signal,
                    include_ml,
                    feature_version
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (ticker, signal_date, include_ml, feature_version)
                DO UPDATE SET
                    composite_signal = EXCLUDED.composite_signal,
                    updated_at = NOW()
                """,
                frames.composite_signals.itertuples(index=False, name=None),
            )
            _executemany(
                cur,
                """
                INSERT INTO forecast_training_rows (
                    ticker,
                    signal_date,
                    composite_signal,
                    weekly_return,
                    active_weekly_return,
                    include_ml,
                    feature_version
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ticker, signal_date, include_ml, feature_version)
                DO UPDATE SET
                    composite_signal = EXCLUDED.composite_signal,
                    weekly_return = EXCLUDED.weekly_return,
                    active_weekly_return = EXCLUDED.active_weekly_return,
                    updated_at = NOW()
                """,
                frames.forecast_training_rows.itertuples(index=False, name=None),
            )


def load_composite_signals_from_store(
    tickers: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    include_ml: bool = False,
    feature_version: str = FEATURE_VERSION,
) -> pd.DataFrame:
    query = """
        SELECT ticker, signal_date, composite_signal
        FROM composite_signal_values
        WHERE include_ml = %s
          AND feature_version = %s
    """
    rows = _load_rows(query, [include_ml, feature_version], tickers, start, end)
    if not rows:
        return pd.DataFrame(dtype=float)
    frame = pd.DataFrame(rows, columns=["ticker", "signal_date", "value"])
    frame["signal_date"] = pd.to_datetime(frame["signal_date"])
    return frame.pivot(index="signal_date", columns="ticker", values="value").sort_index()


def load_weekly_returns_from_store(
    tickers: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    feature_version: str = FEATURE_VERSION,
) -> pd.DataFrame:
    query = """
        SELECT ticker, signal_date, weekly_return
        FROM weekly_asset_returns
        WHERE feature_version = %s
    """
    rows = _load_rows(query, [feature_version], tickers, start, end)
    if not rows:
        return pd.DataFrame(dtype=float)
    frame = pd.DataFrame(rows, columns=["ticker", "signal_date", "value"])
    frame["signal_date"] = pd.to_datetime(frame["signal_date"])
    return frame.pivot(index="signal_date", columns="ticker", values="value").sort_index()


def _load_rows(
    base_query: str,
    params: list[object],
    tickers: list[str] | None,
    start: str | None,
    end: str | None,
) -> list[tuple]:
    conditions = []
    if tickers:
        conditions.append("ticker = ANY(%s)")
        params.append([ticker.upper() for ticker in tickers])
    if start:
        conditions.append("signal_date >= %s")
        params.append(start)
    if end:
        conditions.append("signal_date <= %s")
        params.append(end)
    if conditions:
        base_query += " AND " + " AND ".join(conditions)
    base_query += " ORDER BY signal_date, ticker"
    with get_connection() as conn:
        try:
            return conn.execute(base_query, params).fetchall()
        except errors.UndefinedTable:
            conn.rollback()
            return []


def _wide_to_rows(
    values: pd.DataFrame,
    date_column: str,
    value_name: str,
    feature_version: str,
) -> pd.DataFrame:
    frame = values.stack(future_stack=True).reset_index()
    frame.columns = [date_column, "ticker", value_name]
    frame[date_column] = pd.to_datetime(frame[date_column]).dt.date
    frame["ticker"] = frame["ticker"].astype(str)
    frame["feature_version"] = feature_version
    return frame[["ticker", date_column, value_name, "feature_version"]]


def _weekly_to_rows(
    weekly_returns: pd.DataFrame,
    active_weekly_returns: pd.DataFrame,
    entry_dates: pd.Series,
    exit_dates: pd.Series,
    feature_version: str,
) -> pd.DataFrame:
    rows = []
    for signal_date, values in weekly_returns.iterrows():
        active_values = active_weekly_returns.loc[signal_date]
        for ticker, weekly_return in values.items():
            if pd.isna(weekly_return):
                continue
            rows.append(
                (
                    str(ticker),
                    signal_date.date(),
                    pd.Timestamp(entry_dates.loc[signal_date]).date(),
                    pd.Timestamp(exit_dates.loc[signal_date]).date(),
                    float(weekly_return),
                    float(active_values[ticker]),
                    feature_version,
                )
            )
    return pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "signal_date",
            "entry_date",
            "exit_date",
            "weekly_return",
            "active_weekly_return",
            "feature_version",
        ],
    )


def _signals_to_rows(
    signals: dict[str, pd.DataFrame],
    include_ml: bool,
    feature_version: str,
) -> pd.DataFrame:
    rows = []
    for signal_name, values in signals.items():
        for signal_date, row in values.iterrows():
            for ticker, signal_value in row.items():
                if pd.isna(signal_value):
                    continue
                rows.append(
                    (
                        str(ticker),
                        signal_date.date(),
                        signal_name,
                        float(signal_value),
                        include_ml,
                        feature_version,
                    )
                )
    return pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "signal_date",
            "signal_name",
            "signal_value",
            "include_ml",
            "feature_version",
        ],
    )


def _composite_to_rows(
    composite: pd.DataFrame,
    include_ml: bool,
    feature_version: str,
) -> pd.DataFrame:
    rows = []
    for signal_date, row in composite.iterrows():
        for ticker, signal_value in row.items():
            if pd.isna(signal_value):
                continue
            rows.append(
                (
                    str(ticker),
                    signal_date.date(),
                    float(signal_value),
                    include_ml,
                    feature_version,
                )
            )
    return pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "signal_date",
            "composite_signal",
            "include_ml",
            "feature_version",
        ],
    )


def _forecast_training_to_rows(
    composite: pd.DataFrame,
    weekly_returns: pd.DataFrame,
    active_weekly_returns: pd.DataFrame,
    include_ml: bool,
    feature_version: str,
) -> pd.DataFrame:
    rows = []
    aligned_composite = composite.reindex(weekly_returns.index)
    for signal_date, row in aligned_composite.iterrows():
        if signal_date not in weekly_returns.index:
            continue
        for ticker, signal_value in row.items():
            weekly_return = weekly_returns.loc[signal_date, ticker]
            active_return = active_weekly_returns.loc[signal_date, ticker]
            if pd.isna(signal_value) or pd.isna(weekly_return) or pd.isna(active_return):
                continue
            rows.append(
                (
                    str(ticker),
                    signal_date.date(),
                    float(signal_value),
                    float(weekly_return),
                    float(active_return),
                    include_ml,
                    feature_version,
                )
            )
    return pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "signal_date",
            "composite_signal",
            "weekly_return",
            "active_weekly_return",
            "include_ml",
            "feature_version",
        ],
    )


def _executemany(cur, query: str, rows: Iterable[tuple], chunk_size: int = 5000) -> None:
    chunk = []
    for row in rows:
        chunk.append(row)
        if len(chunk) >= chunk_size:
            cur.executemany(query, chunk)
            chunk.clear()
    if chunk:
        cur.executemany(query, chunk)
