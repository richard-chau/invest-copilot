import duckdb
import polars as pl
import os
from datetime import datetime

class InvestDB:
    def __init__(self, db_path="data/invest_copilot.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = duckdb.connect(db_path)
        self._init_schema()

    def _init_schema(self):
        # 1. Market Data (OHLCV)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS market_data (
                timestamp TIMESTAMP,
                symbol VARCHAR,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume DOUBLE,
                PRIMARY KEY (symbol, timestamp)
            )
        """)
        
        # 2. Options Chain Snapshot (For 0DTE)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS option_chain (
                timestamp TIMESTAMP,
                symbol VARCHAR,
                expiry DATE,
                strike DOUBLE,
                "right" VARCHAR,
                bid DOUBLE,
                ask DOUBLE,
                iv DOUBLE,
                delta DOUBLE,
                gamma DOUBLE
            )
        """)
        
        # 3. Macro Data
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS macro_data (
                date DATE,
                indicator VARCHAR,
                value DOUBLE,
                PRIMARY KEY (indicator, date)
            )
        """)

    def ingest_market_data(self, df: pl.DataFrame):
        """
        Zero-copy ingest from Polars to DuckDB.
        df must have columns: [timestamp, symbol, open, high, low, close, volume]
        """
        # Register Polars DF as a virtual table in DuckDB
        self.conn.register("temp_df", df)
        # Upsert logic (Insert or Replace)
        self.conn.execute("""
            INSERT OR REPLACE INTO market_data 
            SELECT timestamp, symbol, open, high, low, close, volume FROM temp_df
        """)
        self.conn.unregister("temp_df")
        print(f"✅ Ingested {len(df)} rows into market_data.")

    def get_market_data(self, symbols: list, start_date: str) -> pl.DataFrame:
        """
        Zero-copy query from DuckDB to Polars.
        Returns a LazyFrame or DataFrame ready for strategy logic.
        """
        query = f"""
            SELECT * FROM market_data 
            WHERE symbol IN {tuple(symbols) if len(symbols) > 1 else f"('{symbols[0]}')"}
            AND timestamp >= '{start_date}'
            ORDER BY timestamp ASC
        """
        # .pl() converts DuckDB result directly to Polars (Arrow-based)
        return self.conn.execute(query).pl()

    def snapshot_option_chain(self, df: pl.DataFrame):
        """Snapshot current 0DTE chain state."""
        self.conn.register("temp_opt", df)
        self.conn.execute("INSERT INTO option_chain SELECT * FROM temp_opt")
        self.conn.unregister("temp_opt")

# Singleton instance
db = InvestDB()
