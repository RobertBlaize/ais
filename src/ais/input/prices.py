from __future__ import annotations

import pandas as pd
from psycopg import sql

from ais.input.update_database import get_connection


def load_price_tickers_from_database(table_name: str = "daily_bars") -> list[str]:
    query = sql.SQL("SELECT DISTINCT ticker FROM {} ORDER BY ticker").format(
        sql.Identifier(table_name)
    )
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return [str(row[0]) for row in rows]


def load_prices_from_database(
    tickers: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    table_name: str = "daily_bars",
) -> pd.DataFrame:
    conditions = []
    params = []

    if tickers:
        conditions.append("ticker = ANY(%s)")
        params.append([ticker.upper() for ticker in tickers])
    if start:
        conditions.append("bar_date >= %s")
        params.append(start)
    if end:
        conditions.append("bar_date <= %s")
        params.append(end)

    where_clause = sql.SQL("")
    if conditions:
        where_clause = sql.SQL(" WHERE ") + sql.SQL(" AND ").join(
            sql.SQL(condition) for condition in conditions
        )

    query = sql.SQL(
        """
        SELECT ticker, bar_date, COALESCE(adj_close, close) AS price
        FROM {}
        {}
        ORDER BY bar_date, ticker
        """
    ).format(sql.Identifier(table_name), where_clause)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    if not rows:
        raise ValueError("database query returned no price rows")

    frame = pd.DataFrame(rows, columns=["ticker", "bar_date", "price"])
    frame["bar_date"] = pd.to_datetime(frame["bar_date"])
    frame["price"] = frame["price"].astype(float)
    prices = frame.pivot(index="bar_date", columns="ticker", values="price")
    return prices.sort_index().ffill()
