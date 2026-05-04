from datetime import date, timedelta # for working with dates
import yfinance as yf # for downloading financial data from Yahoo Finance
import psycopg # for connecting to PostgreSQL databases
from psycopg import sql # for safely constructing SQL queries with identifiers and literals
import ais.assets as assets # for accessing the list of instruments and their details defined in src/ais/assets.py

# This function checks if the "instruments" table exists, and if not, creates it and populates it with the data from src/ais/assets.py
def create_instruments_table_if_missing(
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="instruments",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    rows = [
        (
            ticker,
            group_name,
            category,
            description,
            ticker in assets.OPTION_UNDERLYINGS,
        )
        for group_name, instruments in assets.ETF_GROUPS.items()
        for ticker, category, description in instruments
    ]

    table_identifier = sql.Identifier(table_name)

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name = %s
                )
                """,
                (table_name,),
            )
            result = cur.fetchone()
            table_exists = result[0] if result is not None else False

            if table_exists:
                return False

            cur.execute(
                sql.SQL(
                    """
                    CREATE TABLE {} (
                        ticker TEXT PRIMARY KEY,
                        asset_group TEXT NOT NULL,
                        category TEXT NOT NULL,
                        description TEXT NOT NULL,
                        is_option_underlying BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                ).format(table_identifier)
            )
            cur.executemany(
                sql.SQL(
                    """
                    INSERT INTO {} (
                        ticker,
                        asset_group,
                        category,
                        description,
                        is_option_underlying
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """
                ).format(table_identifier),
                rows,
            )
            return True

# This function checks if the "daily_bars" table exists, and if not, creates it with the appropriate schema. It returns True if the table was created, and False if it already existed.       
def create_daily_bars_table_if_missing(
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="daily_bars",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name = %s
                )
                """,
                (table_name,),
            )

            result = cur.fetchone()
            table_exists = result[0] if result else False

            if table_exists:
                return False

            cur.execute(
                sql.SQL(
                    """
                    CREATE TABLE {} (
                        ticker TEXT NOT NULL,
                        bar_date DATE NOT NULL,
                        open NUMERIC,
                        high NUMERIC,
                        low NUMERIC,
                        close NUMERIC,
                        adj_close NUMERIC,
                        volume BIGINT,
                        PRIMARY KEY (ticker, bar_date)
                    )
                    """
                ).format(sql.Identifier(table_name))
            )

            return True
        

    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    query = sql.SQL("SELECT MAX(bar_date) FROM {}").format(sql.Identifier(table_name))

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            result = cur.fetchone()
            last_date = result[0] if result else None
            return last_date

# This function should synchronize the instruments in the database with the assets defined in src/ais/assets.py. It should add new instruments, update existing ones, and remove any that are no longer in the assets.py file. It should also delete any price data for removed instruments from the daily_bars table. For now, it just prints the number of instruments that would be synced.
def sync_instruments_with_assets(
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="instruments",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    rows = [
        (
            ticker,
            group_name,
            category,
            description,
            ticker in assets.OPTION_UNDERLYINGS,
        )
        for group_name, instruments in assets.ETF_GROUPS.items()
        for ticker, category, description in instruments
    ]

    current_tickers = [row[0] for row in rows]

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            # Add or update current assets
            cur.executemany(
                sql.SQL(
                    """
                    INSERT INTO {} (
                        ticker,
                        asset_group,
                        category,
                        description,
                        is_option_underlying
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (ticker)
                    DO UPDATE SET
                        asset_group = EXCLUDED.asset_group,
                        category = EXCLUDED.category,
                        description = EXCLUDED.description,
                        is_option_underlying = EXCLUDED.is_option_underlying
                    """
                ).format(sql.Identifier(table_name)),
                rows,
            )

            # Delete price data for removed assets
            cur.execute(
                """
                DELETE FROM daily_bars
                WHERE ticker <> ALL(%s)
                """,
                (current_tickers,),
            )

            # Delete removed assets from instruments
            cur.execute(
                sql.SQL(
                    """
                    DELETE FROM {}
                    WHERE ticker <> ALL(%s)
                    """
                ).format(sql.Identifier(table_name)),
                (current_tickers,),
            )

    return len(rows)

# This function should return the latest date for a given ticker in the daily_bars table. It should return None if there is no data for that ticker. For now, it just returns None.
def get_latest_date_for_ticker(
    ticker,
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="daily_bars",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    query = sql.SQL(
        """
        SELECT MAX(bar_date)
        FROM {}
        WHERE ticker = %s
        """
    ).format(sql.Identifier(table_name))

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (ticker,))
            result = cur.fetchone()

            if result is None:
                return None

            return result[0]

# This function returns the latest available bar_date for every ticker in daily_bars.
# It avoids opening a new database connection for each ticker during updates.
def get_latest_dates_by_ticker(
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="daily_bars",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    query = sql.SQL(
        """
        SELECT ticker, MAX(bar_date)
        FROM {}
        GROUP BY ticker
        """
    ).format(sql.Identifier(table_name))

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            results = cur.fetchall()

    return {ticker: latest_date for ticker, latest_date in results}

# This function should return the latest date for a given ticker in the daily_bars table. It should return None if there is no data for that ticker. For now, it just returns None.
def download_and_update_daily_bars(
    db_user="postgres",
    db_password="1999",
    db_host="localhost",
    db_port=5433,
    db_name="ais",
    table_name="daily_bars",
):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    today = date.today()

    rows_to_insert = []

    latest_dates_by_ticker = get_latest_dates_by_ticker(
        db_user=db_user,
        db_password=db_password,
        db_host=db_host,
        db_port=db_port,
        db_name=db_name,
        table_name=table_name,
    )

    for group_name, instruments in assets.ETF_GROUPS.items():
        for ticker, category, description in instruments:
            latest_date = latest_dates_by_ticker.get(ticker)

            if latest_date is None:
                start_date = "2000-01-01"
                print(f"{ticker}: full download starting {start_date}")
            else:
                start_date = latest_date + timedelta(days=1)

                if start_date > today:
                    print(f"{ticker}: already up to date")
                    continue

                print(f"{ticker}: updating from {start_date} to {today}")

            df = yf.download(
                ticker,
                start=start_date,
                end=today + timedelta(days=1),
                auto_adjust=False,
                progress=False,
            )
            # yfinance may return MultiIndex columns even for a single ticker.
            # Flatten them so row["Date"], row["Open"], etc. are scalar values.
            if df is not None and hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
                df.columns = df.columns.get_level_values(0)

            if df is None or df.empty:
                print(f"{ticker}: no data returned")
                continue

            df = df.reset_index()

            for _, row in df.iterrows():
                raw_date = row["Date"]
                bar_date = raw_date.date() if hasattr(raw_date, "date") else raw_date

                rows_to_insert.append(
                    (
                        ticker,
                        bar_date,
                        float(row["Open"]) if not row["Open"] != row["Open"] else None,
                        float(row["High"]) if not row["High"] != row["High"] else None,
                        float(row["Low"]) if not row["Low"] != row["Low"] else None,
                        float(row["Close"]) if not row["Close"] != row["Close"] else None,
                        float(row["Adj Close"]) if "Adj Close" in row and not row["Adj Close"] != row["Adj Close"] else None,
                        int(row["Volume"]) if not row["Volume"] != row["Volume"] else None,
                    )
                )

    if not rows_to_insert:
        print("No new bars to insert.")
        return 0

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.executemany(
                sql.SQL(
                    """
                    INSERT INTO {} (
                        ticker,
                        bar_date,
                        open,
                        high,
                        low,
                        close,
                        adj_close,
                        volume
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (ticker, bar_date)
                    DO UPDATE SET
                        open = EXCLUDED.open,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        close = EXCLUDED.close,
                        adj_close = EXCLUDED.adj_close,
                        volume = EXCLUDED.volume
                    """
                ).format(sql.Identifier(table_name)),
                rows_to_insert,
            )

    return len(rows_to_insert)

if __name__ == "__main__":
    create_instruments_table_if_missing()
    create_daily_bars_table_if_missing()
    
    synced_count = sync_instruments_with_assets()
    print(f"Synced {synced_count} instruments with assets.py.")
    
    updated_bars_count = download_and_update_daily_bars()
    print(f"Inserted/updated {updated_bars_count} daily bars.")