import duckdb
import polars as pl
from openbb import obb
import os

class MacroHandler:
    def __init__(self, db_path="data/invest_copilot.db"):
        self.db_path = db_path
        # Ensure data dir exists
        os.makedirs("data", exist_ok=True)

    def fetch_and_store_macro(self):
        """Fetch core macro indicators and store in DuckDB."""
        print("Fetching Macro Data via OpenBB...")
        
        # Example: Fed Funds Rate
        try:
            # Note: OpenBB 4.x usage
            fed_rate = obb.economy.fred_series(symbol="FEDFUNDS").to_df()
            fed_rate = pl.from_pandas(fed_rate.reset_index())
            
            # Store in DuckDB
            conn = duckdb.connect(self.db_path)
            conn.execute("CREATE TABLE IF NOT EXISTS macro_fed_funds AS SELECT * FROM fed_rate")
            conn.execute("INSERT OR REPLACE INTO macro_fed_funds SELECT * FROM fed_rate")
            conn.close()
            print("Macro data stored in DuckDB.")
        except Exception as e:
            print(f"OpenBB Error: {e}")

    def get_macro_data(self, table_name):
        conn = duckdb.connect(self.db_path)
        df = conn.execute(f"SELECT * FROM {table_name}").pl()
        conn.close()
        return df
