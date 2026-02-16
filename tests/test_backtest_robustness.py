import polars as pl
import numpy as np
from datetime import datetime, timedelta
from src.logic import backtest_engine
import time

def generate_mock_data(n_days=1000, n_symbols=10, trend=0.001):
    """Generate mock price data with a known trend."""
    data = []
    start_date = datetime(2020, 1, 1)
    for i in range(n_symbols):
        symbol = f"SYM_{i}"
        price = 100.0
        for d in range(n_days):
            # Deterministic price movement
            price *= (1 + trend) 
            data.append({
                "timestamp": start_date + timedelta(days=d),
                "symbol": symbol,
                "close": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "signal": 1.0 # Always buy
            })
    return pl.DataFrame(data)

def test_robustness():
    print("🧪 Testing Backtest Robustness...")
    
    # Scenario A: Deterministic Profit (1% daily)
    # 10 days, 1 symbol, 1% daily return. 
    # Equity should be 1.01^9 * 10000 (since 1st day has no prev signal)
    df_win = generate_mock_data(n_days=10, n_symbols=1, trend=0.01)
    results = backtest_engine(df_win, lambda x: x) # Strategy returns the signal column as is
    
    expected_final = 10000 * (1.01 ** 9)
    assert abs(results["final_equity"] - expected_final) < 0.1
    print(f"✅ Logic Check (Winner): Expected {expected_final:.2f}, Got {results['final_equity']}")

    # Scenario B: No Signals
    df_no_signal = df_win.with_columns(pl.lit(0.0).alias("signal"))
    results_none = backtest_engine(df_no_signal, lambda x: x)
    assert results_none["final_equity"] == 10000
    assert results_none["sharpe"] == 0
    print("✅ Logic Check (No Signals): System stayed in cash.")

    # Scenario C: Efficiency Stress Test
    # 100 symbols, 2500 days (~10 years of data), 250k rows
    print("🚀 Running Efficiency Stress Test (250,000 rows)...")
    df_large = generate_mock_data(n_days=2500, n_symbols=100)
    
    start_time = time.time()
    results_large = backtest_engine(df_large, lambda x: x)
    duration = time.time() - start_time
    
    print(f"✅ Performance: 250k rows processed in {duration:.4f} seconds.")
    assert duration < 0.5 # Should be way under 500ms on any modern VPS

if __name__ == "__main__":
    test_robustness()
