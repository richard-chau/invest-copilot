import os
import polars as pl
from alpaca.trading.client import TradingClient
from ib_insync import IB, MarketOrder
from openbb import obb
from dotenv import load_dotenv

load_dotenv()

class Gateway:
    def __init__(self):
        # Execution Client: Alpaca Paper
        endpoint = os.getenv("ALPACA_ENDPOINT", "https://paper-api.alpaca.markets/v2")
        base_url = endpoint.split('/v2')[0]
        key = os.getenv("ALPACA_API_KEY")
        secret = os.getenv("ALPACA_SECRET_KEY")
        
        self.trade_client = TradingClient(key, secret, paper=True, url_override=base_url)
        self.ib = IB()
        self.check_connectivity()

    def check_connectivity(self):
        """Verify Alpaca API access on startup."""
        try:
            acc = self.trade_client.get_account()
            print(f"✅ Alpaca Connected. Account: {acc.account_number} | Status: {acc.status}")
        except Exception as e:
            print(f"⚠️ Alpaca Execution Client (Paper) Offline/Auth Failed: {e}")
            pass

    def get_stock_bars(self, symbols):
        """Use OpenBB (Yahoo Finance) for robust data acquisition."""
        from datetime import datetime, timedelta
        start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        try:
            raw = obb.equity.price.historical(symbol=",".join(symbols), start_date=start_date, provider="yfinance").to_df()
            return pl.from_pandas(raw.reset_index()).rename({
                'date': 'timestamp', 'symbol': 'symbol', 'close': 'close', 
                'open': 'open', 'high': 'high', 'low': 'low', 'volume': 'volume'
            })
        except Exception as e:
            print(f"Data Fetch Error (OpenBB): {e}")
            return pl.DataFrame()

    async def ib_trade(self, action, contract, qty=1):
        """Standard IBKR trade execution."""
        try:
            if not self.ib.isConnected():
                await self.ib.connectAsync(os.getenv("IBKR_HOST", '127.0.0.1'), int(os.getenv("IBKR_PORT", 7497)), clientId=1)
            await self.ib.qualifyContractsAsync(contract)
            trade = self.ib.placeOrder(contract, MarketOrder(action, qty))
            return trade
        except Exception as e:
            print(f"IBKR Error: {e}")
            return None

    def alpaca_trade(self, symbol, qty, side="buy"):
        """Standard Alpaca trade execution."""
        from alpaca.trading.requests import MarketOrderRequest
        from alpaca.trading.enums import OrderSide, TimeInForce
        try:
            req = MarketOrderRequest(
                symbol=symbol, qty=qty, 
                side=OrderSide.BUY if side=="buy" else OrderSide.SELL,
                time_in_force=TimeInForce.GTC
            )
            return self.trade_client.submit_order(req)
        except Exception as e:
            print(f"Alpaca Error: {e}")
            return None

    def get_macro(self, symbol="FEDFUNDS"):
        return pl.from_pandas(obb.economy.fred_series(symbol=symbol).to_df().reset_index())
