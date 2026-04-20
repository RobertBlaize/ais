from src.ais import update_database

if __name__ == "__main__":
    # Test get_latest_date function
    latest_date = update_database.get_latest_date(
        db_user="postgres",
        db_password="1999",
        db_host="localhost",
        db_port=5433,
        db_name="ais",
        table_name="daily_bars"
    )
        
    # Test update_database function
    update_database.update_database()