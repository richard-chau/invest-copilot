import polars as pl
import pytest
from src.data.db import db
from datetime import datetime

def test_db_ingest_and_query():
    # 1. Prepare mock data
    mock_data = pl.DataFrame({
        "timestamp": [datetime(2026, 1, 1), datetime(2026, 1, 2)],
        "symbol": ["AAPL", "AAPL"],
        "open": [150.0, 155.0],
        "high": [152.0, 157.0],
        "low": [148.0, 154.0],
        "close": [151.0, 156.0],
        "volume": [1000.0, 1100.0]
    })

    # 2. Test Ingest
    db.ingest_market_data(mock_data)

    # 3. Test Query
    queried_df = db.get_market_data(["AAPL"], "2026-01-01")
    
    assert queried_df.height == 2
    assert queried_df["symbol"][0] == "AAPL"
    assert queried_df["close"][0] == 151.0
    print("✅ Database Ingest/Query Integration OK")

def test_option_chain_snapshot():
    mock_chain = pl.DataFrame({
        "timestamp": [datetime.now()],
        "symbol": ["SPY"],
        "expiry": [datetime(2026, 2, 20).date()],
        "strike": [500.0],
        "right": ["C"],
        "bid": [2.5],
        "ask": [2.6],
        "iv": [0.15],
        "delta": [0.5],
        "gamma": [0.02]
    })
    
    db.snapshot_option_chain(mock_chain)
    # Verify via duckdb direct connection
    res = db.conn.execute("SELECT count(*) FROM option_chain WHERE symbol='SPY'").fetchone()
    assert res[0] > 0
    print("✅ Option Chain Snapshot Integration OK")

if __name__ == "__main__":
    test_db_ingest_and_query()
    test_option_chain_snapshot()
