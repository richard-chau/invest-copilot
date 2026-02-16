from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.gateway import Gateway
from src.logic import backtest_engine, sector_rotation
import polars as pl
import os

app = FastAPI(title="Invest-Copilot Dashboard API")

# Enable CORS for React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

gw = Gateway()

@app.get("/api/account")
def get_account():
    acc = gw.trade_client.get_account()
    return {
        "equity": acc.equity,
        "cash": acc.cash,
        "buying_power": acc.buying_power,
        "pnl": acc.equity - acc.last_equity
    }

@app.get("/api/signals")
def get_signals():
    df = gw.get_stock_bars(["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"])
    res = sector_rotation(df)
    latest = res.filter(pl.col("timestamp") == res["timestamp"].max())
    return latest.to_dicts()

@app.get("/api/backtest")
def run_bt():
    df = gw.get_stock_bars(["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"])
    return backtest_engine(df, sector_rotation)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
