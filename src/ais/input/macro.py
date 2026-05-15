from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from io import StringIO
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd
from psycopg import errors, sql

from ais.input.update_database import get_connection


MACRO_FEATURE_VERSION = "v1"
DEFAULT_MACRO_START = "1990-01-01"


@dataclass(frozen=True)
class FredSeriesDefinition:
    series_id: str
    feature_name: str
    description: str
    frequency: str
    units: str
    transform: str = "level"


@dataclass(frozen=True)
class MacroRefreshResult:
    observation_rows: int
    feature_rows: int


DEFAULT_FRED_SERIES: tuple[FredSeriesDefinition, ...] = (
    FredSeriesDefinition(
        series_id="INDPRO",
        feature_name="growth",
        description="Industrial Production Index",
        frequency="monthly",
        units="index",
        transform="pct_change_12m",
    ),
    FredSeriesDefinition(
        series_id="PAYEMS",
        feature_name="labor",
        description="All Employees, Total Nonfarm",
        frequency="monthly",
        units="thousands",
        transform="pct_change_12m",
    ),
    FredSeriesDefinition(
        series_id="CPIAUCSL",
        feature_name="inflation",
        description="Consumer Price Index for All Urban Consumers",
        frequency="monthly",
        units="index",
        transform="pct_change_12m",
    ),
    FredSeriesDefinition(
        series_id="FEDFUNDS",
        feature_name="policy_rate",
        description="Effective Federal Funds Rate",
        frequency="monthly",
        units="percent",
        transform="level",
    ),
    FredSeriesDefinition(
        series_id="T10Y2Y",
        feature_name="yield_curve",
        description="10-Year Treasury Minus 2-Year Treasury",
        frequency="daily",
        units="percent",
        transform="level",
    ),
    FredSeriesDefinition(
        series_id="BAA10Y",
        feature_name="credit_spread",
        description="Moody's Baa Corporate Bond Yield Minus 10-Year Treasury",
        frequency="daily",
        units="percent",
        transform="level",
    ),
    FredSeriesDefinition(
        series_id="NFCI",
        feature_name="financial_conditions",
        description="Chicago Fed National Financial Conditions Index",
        frequency="weekly",
        units="index",
        transform="level",
    ),
)


def create_macro_tables() -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS macro_series (
                    series_id TEXT PRIMARY KEY,
                    feature_name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL,
                    frequency TEXT NOT NULL,
                    units TEXT NOT NULL,
                    transform TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'FRED',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS macro_observations (
                    series_id TEXT NOT NULL REFERENCES macro_series(series_id),
                    observation_date DATE NOT NULL,
                    value DOUBLE PRECISION NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (series_id, observation_date)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS macro_features (
                    feature_name TEXT NOT NULL,
                    feature_date DATE NOT NULL,
                    feature_value DOUBLE PRECISION NOT NULL,
                    feature_version TEXT NOT NULL DEFAULT 'v1',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (feature_name, feature_date, feature_version)
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_macro_observations_date
                ON macro_observations (observation_date)
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_macro_features_date
                ON macro_features (feature_date)
                """
            )


def sync_macro_series_metadata(
    series_definitions: tuple[FredSeriesDefinition, ...] = DEFAULT_FRED_SERIES,
) -> int:
    create_macro_tables()
    rows = [
        (
            definition.series_id,
            definition.feature_name,
            definition.description,
            definition.frequency,
            definition.units,
            definition.transform,
        )
        for definition in series_definitions
    ]
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO macro_series (
                    series_id,
                    feature_name,
                    description,
                    frequency,
                    units,
                    transform
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (series_id)
                DO UPDATE SET
                    feature_name = EXCLUDED.feature_name,
                    description = EXCLUDED.description,
                    frequency = EXCLUDED.frequency,
                    units = EXCLUDED.units,
                    transform = EXCLUDED.transform,
                    updated_at = NOW()
                """,
                rows,
            )
    return len(rows)


def refresh_macro_data(
    start: str | None = None,
    end: str | None = None,
    series_definitions: tuple[FredSeriesDefinition, ...] = DEFAULT_FRED_SERIES,
    feature_version: str = MACRO_FEATURE_VERSION,
) -> MacroRefreshResult:
    sync_macro_series_metadata(series_definitions)
    end_date = _parse_date(end) if end else date.today()
    latest_dates = get_latest_macro_dates(
        [definition.series_id for definition in series_definitions]
    )

    observation_rows: list[tuple[str, date, float]] = []
    for definition in series_definitions:
        latest_date = latest_dates.get(definition.series_id)
        if start:
            download_start = _parse_date(start)
        elif latest_date is None:
            download_start = _parse_date(DEFAULT_MACRO_START)
        else:
            download_start = latest_date + timedelta(days=1)

        if download_start > end_date:
            continue

        series = download_fred_series(
            definition.series_id,
            start=download_start.isoformat(),
            end=end_date.isoformat(),
        )
        observation_rows.extend(
            (definition.series_id, index.date(), float(value))
            for index, value in series.items()
            if pd.notna(value)
        )

    inserted_observations = upsert_macro_observations(observation_rows)
    observations = load_macro_observations_from_database(
        series_ids=[definition.series_id for definition in series_definitions]
    )
    features = build_macro_features(observations, series_definitions)
    inserted_features = upsert_macro_features(
        features,
        feature_version=feature_version,
    )
    return MacroRefreshResult(
        observation_rows=inserted_observations,
        feature_rows=inserted_features,
    )


def download_fred_series(
    series_id: str,
    start: str | None = None,
    end: str | None = None,
) -> pd.Series:
    params = {"id": series_id}
    if start:
        params["observation_start"] = start
    if end:
        params["observation_end"] = end

    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?" + urlencode(params)
    with urlopen(url, timeout=30) as response:
        content = response.read().decode("utf-8")

    frame = pd.read_csv(StringIO(content))
    if "observation_date" not in frame or series_id not in frame:
        raise ValueError(f"unexpected FRED response for {series_id}")

    frame["observation_date"] = pd.to_datetime(frame["observation_date"])
    values = pd.to_numeric(frame[series_id], errors="coerce")
    series = pd.Series(values.values, index=frame["observation_date"], name=series_id)
    return series.dropna().sort_index()


def get_latest_macro_dates(series_ids: list[str]) -> dict[str, date]:
    if not series_ids:
        return {}
    query = """
        SELECT series_id, MAX(observation_date)
        FROM macro_observations
        WHERE series_id = ANY(%s)
        GROUP BY series_id
    """
    with get_connection() as conn:
        try:
            rows = conn.execute(query, (series_ids,)).fetchall()
        except errors.UndefinedTable:
            conn.rollback()
            return {}
    return {series_id: latest_date for series_id, latest_date in rows}


def upsert_macro_observations(rows: list[tuple[str, date, float]]) -> int:
    if not rows:
        return 0
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO macro_observations (
                    series_id,
                    observation_date,
                    value
                )
                VALUES (%s, %s, %s)
                ON CONFLICT (series_id, observation_date)
                DO UPDATE SET
                    value = EXCLUDED.value,
                    updated_at = NOW()
                """,
                rows,
            )
    return len(rows)


def load_macro_observations_from_database(
    series_ids: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    query = """
        SELECT series_id, observation_date, value
        FROM macro_observations
        WHERE TRUE
    """
    params: list[object] = []
    if series_ids:
        query += " AND series_id = ANY(%s)"
        params.append(series_ids)
    if start:
        query += " AND observation_date >= %s"
        params.append(start)
    if end:
        query += " AND observation_date <= %s"
        params.append(end)
    query += " ORDER BY observation_date, series_id"

    with get_connection() as conn:
        try:
            rows = conn.execute(query, params).fetchall()
        except errors.UndefinedTable:
            conn.rollback()
            return pd.DataFrame(dtype=float)

    if not rows:
        return pd.DataFrame(dtype=float)
    frame = pd.DataFrame(rows, columns=["series_id", "observation_date", "value"])
    frame["observation_date"] = pd.to_datetime(frame["observation_date"])
    return frame.pivot(
        index="observation_date",
        columns="series_id",
        values="value",
    ).sort_index()


def build_macro_features(
    observations: pd.DataFrame,
    series_definitions: tuple[FredSeriesDefinition, ...] = DEFAULT_FRED_SERIES,
) -> pd.DataFrame:
    if observations.empty:
        return pd.DataFrame(dtype=float)

    values = observations.copy()
    values.index = pd.to_datetime(values.index)
    values = values.sort_index()

    features = pd.DataFrame(index=values.index)
    for definition in series_definitions:
        if definition.series_id not in values:
            continue
        raw = values[definition.series_id].astype(float).dropna()
        transformed = _transform_macro_series(raw, definition.transform)
        features[definition.feature_name] = transformed
    return features.dropna(how="all").sort_index()


def upsert_macro_features(
    features: pd.DataFrame,
    feature_version: str = MACRO_FEATURE_VERSION,
) -> int:
    if features.empty:
        return 0
    rows = []
    for feature_date, values in features.iterrows():
        for feature_name, feature_value in values.items():
            if pd.isna(feature_value):
                continue
            rows.append(
                (
                    str(feature_name),
                    pd.Timestamp(feature_date).date(),
                    float(feature_value),
                    feature_version,
                )
            )
    if not rows:
        return 0

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO macro_features (
                    feature_name,
                    feature_date,
                    feature_value,
                    feature_version
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (feature_name, feature_date, feature_version)
                DO UPDATE SET
                    feature_value = EXCLUDED.feature_value,
                    updated_at = NOW()
                """,
                rows,
            )
    return len(rows)


def load_macro_features_from_database(
    feature_names: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    feature_version: str = MACRO_FEATURE_VERSION,
) -> pd.DataFrame:
    query = """
        SELECT feature_name, feature_date, feature_value
        FROM macro_features
        WHERE feature_version = %s
    """
    params: list[object] = [feature_version]
    if feature_names:
        query += " AND feature_name = ANY(%s)"
        params.append(feature_names)
    if start:
        query += " AND feature_date >= %s"
        params.append(start)
    if end:
        query += " AND feature_date <= %s"
        params.append(end)
    query += " ORDER BY feature_date, feature_name"

    with get_connection() as conn:
        try:
            rows = conn.execute(query, params).fetchall()
        except errors.UndefinedTable:
            conn.rollback()
            return pd.DataFrame(dtype=float)

    if not rows:
        return pd.DataFrame(dtype=float)
    frame = pd.DataFrame(rows, columns=["feature_name", "feature_date", "value"])
    frame["feature_date"] = pd.to_datetime(frame["feature_date"])
    return frame.pivot(
        index="feature_date",
        columns="feature_name",
        values="value",
    ).sort_index()


def _transform_macro_series(values: pd.Series, transform: str) -> pd.Series:
    if transform == "level":
        return values
    if transform == "diff":
        return values.diff()
    if transform == "pct_change":
        return values.pct_change(fill_method=None)
    if transform == "pct_change_12m":
        return values.pct_change(periods=12, fill_method=None)
    if transform == "change_12m":
        return values.diff(12)
    raise ValueError(f"unsupported macro transform: {transform}")


def _parse_date(raw_value: str) -> date:
    parsed = date.fromisoformat(raw_value)
    return parsed
