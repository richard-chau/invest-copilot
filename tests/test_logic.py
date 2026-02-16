import polars as pl
import pytest
from datetime import datetime, timedelta
from src.logic import sector_rotation, value_invest, zero_dte_spike

@pytest.fixture
def mock_df():
    # Create a 200-day mock dataset for 2 symbols
    base_ts = datetime(2026, 1, 1)
    data = []
    for i in range(250):
        ts = base_ts + timedelta(days=i)
        # XLK trending up, SPY flat
        data.append({"timestamp": ts, "symbol": "XLK", "close": 100 + i * 0.5, "high": 102 + i * 0.5, "low": 98 + i * 0.5})
        data.append({"timestamp": ts, "symbol": "SPY", "close": 100, "high": 101, "low": 99})
    return pl.DataFrame(data)

def test_sector_rotation(mock_df):
    results = sector_rotation(mock_df, top_n=1)
    # On the last day, XLK should have higher momentum than SPY
    latest = results.filter(pl.col("timestamp") == results["timestamp"].max())
    assert "XLK" in latest["symbol"].to_list()
    assert "SPY" not in latest["symbol"].to_list()

def test_value_invest(mock_df):
    # Drop XLK to 50 (way below MA200)
    crash_data = mock_df.to_dicts()
    crash_data.append({"timestamp": datetime(2027, 1, 1), "symbol": "XLK", "close": 50, "high": 55, "low": 45})
    df = pl.DataFrame(crash_data)
    results = value_invest(df)
    assert "XLK" in results["symbol"].to_list()

def test_zero_dte_spike(mock_df):
    # Create a huge spike on the last day
    spike_data = mock_df.to_dicts()
    spike_data.append({"timestamp": datetime(2027, 1, 1), "symbol": "SPY", "close": 100, "high": 200, "low": 50})
    df = pl.DataFrame(spike_data)
    results = zero_dte_spike(df)
    assert "SPY" in results["symbol"].to_list()
