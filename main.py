import asyncio
import os
import polars as pl
from src.core import core
from src.logic import sector_rotation, value_invest, zero_dte_spike, backtest_engine
from src.gateway import Gateway
from src.data.db import db
from datetime import datetime

# Symbols for screening
SECTOR_ETFS = ["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"]
VAL_WATCHLIST = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "BRK.B", "V", "JNJ", "WMT", "JPM"]

async def run_strategies():
    gw = Gateway()
    core.notify("SYSTEM", "Invest-Copilot Engine Running", p0=True)

    while True:
        now = datetime.now()
        print(f"\n--- Cycle Start: {now.strftime('%Y-%m-%d %H:%M:%S')} ---")

        # 1. Perception Layer
        all_symbols = list(set(SECTOR_ETFS + VAL_WATCHLIST))
        try:
            df = gw.get_stock_bars(all_symbols)
            db.ingest_market_data(df) # Persist to DuckDB
        except Exception as e:
            core.notify("ERROR", f"Failed to fetch market data: {e}", p0=True)
            await asyncio.sleep(60)
            continue

        # 2. MANDATORY BACKTEST (Safety First)
        bt_results = backtest_engine(df, sector_rotation)
        print(f"📊 Backtest Check: Sharpe {bt_results['sharpe']}, MDD {bt_results['mdd']}%")
        
        if bt_results['sharpe'] < 0.5 or bt_results['mdd'] < -15:
            core.notify("SAFETY_HALT", f"Strategy underperforming (MDD {bt_results['mdd']}%). Trading disabled.", p0=True)
            await asyncio.sleep(3600)
            continue

        # 3. Brain (Signals)
        top_sectors = sector_rotation(df, top_n=3)
        sector_list = top_sectors.filter(pl.col("timestamp") == top_sectors["timestamp"].max())["symbol"].to_list()
        
        # Value Investing (Dip detection)
        value_buys = value_invest(df)
        val_list = value_buys.filter(pl.col("timestamp") == value_buys["timestamp"].max())["symbol"].to_list()

        # 0DTE Spikes (Volatility)
        spikes = zero_dte_spike(df)
        spike_list = spikes.filter(pl.col("timestamp") == spikes["timestamp"].max())["symbol"].to_list()

        # 3. Decision & Execution Layer (Hands)
        # Handle Sector Signals
        if sector_list:
            msg = f"Momentum Shift: {', '.join(sector_list)}"
            core.notify("SECTOR", msg, p0=True)
            core.snapshot("SECTOR", top_sectors.filter(pl.col("timestamp") == top_sectors["timestamp"].max()))
            # REAL TRADE ENABLED: buy 1 share if risk check passes
            for sym in sector_list:
                if core.risk_check(150, 0):
                    core.notify("TRADE", f"Executing Buy Order for {sym}")
                    gw.alpaca_trade(sym, 1)

        # Handle Value Signals
        if val_list:
            msg = f"Value Dip Detected: {', '.join(val_list)}"
            core.notify("VALUE", msg, p0=True)
            core.snapshot("VALUE", value_buys.filter(pl.col("timestamp") == value_buys["timestamp"].max()))

        # Handle 0DTE Spikes
        if spike_list:
            msg = f"Volatility Spike (0DTE Opt): {', '.join(spike_list)}"
            core.notify("0DTE", msg, p0=True)
            core.snapshot("0DTE", spikes.filter(pl.col("timestamp") == spikes["timestamp"].max()))

        # 4. Wait for next cycle (e.g., 1 hour)
        print("Cycle Complete. Sleeping for 1 hour...")
        await asyncio.sleep(3600)

if __name__ == "__main__":
    try:
        asyncio.run(run_strategies())
    except KeyboardInterrupt:
        core.notify("SYSTEM", "Engine Stopped by User", p0=False)
