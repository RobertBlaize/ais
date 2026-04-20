from datetime import date # for working with dates
import psycopg # Postgresql database adapter for Python

# This function should return the latest date in the database
def get_latest_date(db_user, db_password, db_host, db_port, db_name, table_name):
    conn_string = (
        f"dbname={db_name} "
        f"user={db_user} "
        f"password={db_password} "
        f"host={db_host} "
        f"port={db_port}"
    )

    query = f"SELECT MAX(bar_date) AS last_date FROM {table_name};"

    with psycopg.connect(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            result = cur.fetchone()
            last_date = result[0] if result else None
            return last_date

# TODO: write function that checks the latest date in the postgresql database and downloads the 
# dates from the API that are newer than the latest date in the database
 
def update_database():
    today = date.today()
    latest_date_in_db = get_latest_date(
        db_user="postgres",
        db_password="1999",
        db_host="localhost",
        db_port=5433,
        db_name="ais",
        table_name="daily_bars",
    )

    if latest_date_in_db is None:
        print("Table is empty. Need full initial download.")
    elif today > latest_date_in_db:
        print(f"Database is outdated. Latest date in DB: {latest_date_in_db}")
    else:
        print("Database is already up to date.")