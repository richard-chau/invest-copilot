#!/usr/bin/env python3
"""
板块轮动策略回测脚本

运行方式:
    python3 scripts/run_backtest.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import polars as pl
from datetime import datetime, timedelta
import numpy as np

from src.screener.sector_screener import SectorRotationScreener
from src.screener.backtest import SectorRotationBacktest

SECTOR_ETFS = ["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"]


def fetch_historical_data(symbols: list, days: int = 500) -> pl.DataFrame:
    """获取历史数据"""
    try:
        from openbb import obb
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        print(f"Fetching data from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}...")
        
        all_symbols = list(set(symbols + ["SPY"]))
        
        raw = obb.equity.price.historical(
            symbol=",".join(all_symbols),
            start_date=start_date.strftime("%Y-%m-%d"),
            provider="yfinance"
        ).to_df()
        
        df = pl.from_pandas(raw.reset_index()).rename({
            'date': 'timestamp',
            'symbol': 'symbol',
            'close': 'close',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'volume': 'volume'
        })
        
        print(f"Fetched {len(df)} rows for {len(df['symbol'].unique())} symbols")
        return df
        
    except Exception as e:
        print(f"Error fetching data: {e}")
        return pl.DataFrame()


def generate_synthetic_data(num_days: int = 500) -> pl.DataFrame:
    """生成合成数据用于测试"""
    np.random.seed(42)
    
    symbols = SECTOR_ETFS + ["SPY"]
    start_date = datetime(2022, 1, 1)
    dates = [start_date + timedelta(days=i) for i in range(num_days)]
    
    base_prices = {
        "SPY": 400,
        "XLK": 150,
        "XLF": 35,
        "XLY": 160,
        "XLE": 85,
        "XLV": 130,
        "XLI": 110,
        "XLB": 85,
        "XLU": 65,
        "XLP": 70,
        "XLRE": 40,
        "XLC": 55
    }
    
    trends = {
        "SPY": 0.08,
        "XLK": 0.15,
        "XLF": -0.02,
        "XLY": 0.05,
        "XLE": 0.03,
        "XLV": 0.04,
        "XLI": 0.02,
        "XLB": -0.01,
        "XLU": 0.01,
        "XLP": 0.02,
        "XLRE": -0.05,
        "XLC": 0.10
    }
    
    data = []
    for symbol in symbols:
        base = base_prices.get(symbol, 100)
        trend = trends.get(symbol, 0)
        
        prices = [base]
        for i in range(num_days - 1):
            daily_trend = trend / num_days
            noise = np.random.normal(0, 0.015)
            change = daily_trend + noise
            new_price = prices[-1] * (1 + change)
            prices.append(max(new_price, 1))
        
        for i, (date, price) in enumerate(zip(dates, prices)):
            data.append({
                "timestamp": date,
                "symbol": symbol,
                "open": price * 0.99,
                "high": price * 1.01,
                "low": price * 0.98,
                "close": price,
                "volume": int(np.random.uniform(1000000, 10000000))
            })
    
    return pl.DataFrame(data)


def run_backtest(price_df: pl.DataFrame):
    """运行回测"""
    print("\n" + "=" * 60)
    print("板块轮动策略回测")
    print("=" * 60)
    
    screener = SectorRotationScreener()
    
    print("\n1. 当前板块分析...")
    report = screener.analyze(price_df)
    print(report.summary)
    
    print("\n" + "-" * 60)
    print("2. 策略对比回测...")
    
    strategies = ["momentum", "signal", "hybrid"]
    results_comparison = []
    
    for strategy in strategies:
        backtest = SectorRotationBacktest(price_df)
        results = backtest.run_backtest(
            holding_period=20, 
            top_n=3, 
            rebalance_freq=20,
            strategy=strategy
        )
        
        results_comparison.append({
            "strategy": strategy,
            "total_return": results.get('total_return', 0),
            "annual_return": results.get('annual_return', 0),
            "sharpe": results.get('sharpe', 0),
            "max_drawdown": results.get('max_drawdown', 0),
            "excess_return": results.get('excess_return', 0)
        })
    
    print(f"\n{'策略':<12} {'总收益':>10} {'年化收益':>10} {'Sharpe':>8} {'最大回撤':>10} {'超额收益':>10}")
    print("-" * 60)
    for r in results_comparison:
        print(f"{r['strategy']:<12} {r['total_return']:>9.2%} {r['annual_return']:>9.2%} {r['sharpe']:>8.2f} {r['max_drawdown']:>9.2%} {r['excess_return']:>9.2%}")
    
    print("\n" + "-" * 60)
    print("3. 信号准确性测试 (20日前瞻收益)...")
    
    backtest = SectorRotationBacktest(price_df)
    signal_accuracy = backtest.test_signal_accuracy(forward_days=20)
    
    print(f"\n{'信号类型':<25} {'数量':>8} {'平均收益':>12} {'胜率':>10}")
    print("-" * 60)
    for key, value in signal_accuracy.items():
        print(f"{key:<25} {value.get('count', 0):>8} {value.get('avg_return', 0):>11.2%} {value.get('win_rate', 0):>9.2%}")
    
    print("\n" + "=" * 60)
    
    return results_comparison


def main():
    print("尝试获取真实市场数据...")
    price_df = fetch_historical_data(SECTOR_ETFS + ["SPY"], days=500)
    
    if len(price_df) == 0:
        print("无法获取真实数据，使用合成数据进行演示...")
        price_df = generate_synthetic_data(500)
    
    results = run_backtest(price_df)
    
    return results


if __name__ == "__main__":
    main()
