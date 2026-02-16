import polars as pl
from openbb import obb
from src.logic import sector_rotation, value_invest
from src.core import core
from datetime import datetime, timedelta

def run_live_validation():
    core.notify("VALIDATION", "Fetching live data via OpenBB (Yahoo Finance)...", p0=False)
    
    # 1. 定义板块 ETF
    symbols = ["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"]
    
    # 2. 获取过去 1 年的数据
    start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    
    try:
        # 使用 OpenBB yfinance provider 获取历史数据
        raw_data = obb.equity.price.historical(
            symbol=",".join(symbols), 
            start_date=start_date, 
            provider="yfinance"
        ).to_df()
        
        # 3. 转换为 Polars 并对齐 Schema
        # OpenBB 返回的 DF 索引通常是 [date, symbol]
        df = pl.from_pandas(raw_data.reset_index())
        df = df.rename({"date": "timestamp", "symbol": "symbol", "close": "close"})
        
        core.notify("DATA_LOADED", f"Retrieved {len(df)} rows of market data.")

        # 4. 运行板块轮动内核 (Medium Term)
        signals = sector_rotation(df, top_n=3)
        
        # 获取最新日期及其信号
        latest_date = signals["timestamp"].max()
        current_signals = signals.filter(pl.col("timestamp") == latest_date)
        
        to_buy = current_signals["symbol"].to_list()
        
        print("\n" + "="*40)
        # Fix: handle if latest_date is already a date object
        display_date = latest_date.date() if hasattr(latest_date, 'date') else latest_date
        print(f"📊 LIVE ANALYSIS DATE: {display_date}")
        print(f"✅ TOP MOMENTUM SECTORS: {', '.join(to_buy)}")
        print("="*40)

        # 5. 运行价投内核 (Long Term - 抄底信号)
        value_signals = value_invest(df)
        if not value_signals.is_empty():
            latest_value = value_signals.filter(pl.col("timestamp") == latest_date)
            if not latest_value.is_empty():
                print(f"💎 VALUE BUY OPPORTUNITY: {latest_value['symbol'].to_list()}")
        else:
            print("ℹ️ No Value/Undervalued signals currently.")

        # 6. 发送通知
        core.notify("STRATEGY_REPORT", f"Top Sectors: {', '.join(to_buy)}", p0=True)

    except Exception as e:
        print(f"❌ Error during validation: {e}")

if __name__ == "__main__":
    # 确保 data 目录存在
    import os
    os.makedirs("data", exist_ok=True)
    run_live_validation()
