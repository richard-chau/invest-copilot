import os
import asyncio
from ib_insync import IB, Stock, Option, MarketOrder, LimitOrder, util
from src.core.notifier import notifier
from src.core.state_manager import state_manager
from dotenv import load_dotenv

load_dotenv()

class IBKRExecutor:
    def __init__(self):
        self.ib = IB()
        self.host = os.getenv("IBKR_HOST", "127.0.0.1")
        self.port = int(os.getenv("IBKR_PORT", 7497))
        self.client_id = int(os.getenv("IBKR_CLIENT_ID", 1))

    async def connect(self):
        if not self.ib.isConnected():
            await self.ib.connectAsync(self.host, self.port, clientId=self.client_id)
            print(f"IBKR Connected to {self.host}:{self.port}")

    async def place_option_order(self, symbol, expiry, strike, right, qty, order_type="MARKET", limit_price=None):
        """Place an option order (e.g., for 0DTE or Sector Buy Call)."""
        await self.connect()
        
        contract = Option(symbol, expiry, strike, right, 'SMART')
        await self.ib.qualifyContractsAsync(contract)
        
        if order_type == "MARKET":
            order = MarketOrder('BUY', qty)
        else:
            order = LimitOrder('BUY', qty, limit_price)
        
        trade = self.ib.placeOrder(contract, order)
        
        # Async wait for fill
        while not trade.isDone():
            await asyncio.sleep(1)
        
        if trade.orderStatus.status == 'Filled':
            msg = f"IBKR Filled: {qty} {symbol} {expiry} {strike}{right} at {trade.orderStatus.avgFillPrice}"
            notifier.notify_bark("Trade Filled", msg)
            notifier.notify_telegram(msg)
            # Update state
            state_manager.update_position("ibkr_main", f"{symbol}_{expiry}_{strike}{right}", qty, trade.orderStatus.avgFillPrice, "options")
            return trade
        else:
            notifier.notify_bark("Trade Failed", f"IBKR Order {symbol} status: {trade.orderStatus.status}")
            return None

    def disconnect(self):
        self.ib.disconnect()
