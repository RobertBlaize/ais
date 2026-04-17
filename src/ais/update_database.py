from datetime import date
from sqlalchemy import create_engine, text

# This function should return the latest date in the database
def get_latest_date(db_user, db_password, db_host, db_port, db_name, table_name):
    engine =  create_engine(f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
    query = text(f"SELECT MAX(date) AS last_date FROM {table_name};")
    with engine.connect() as conn:
        result = conn.execute(query).fetchone()
        last_date = result[0] # this will be a datetime.date or None
        return last_date

# TODO: write function that checks the latest date in the postgresql database and downloads the 
# dates from the API that are newer than the latest date in the database
 
def update_database():
    today = date.today()
    latest_date_in_db = last_db_date = get_latest_date(
        db_user="postgres",
    db_password="your_password",
    db_host="localhost",
    db_port=5432,
    db_name="investment_system",
    table_name="ohlcv_data"
)
    if (today > latest_date_in_db):