import os
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from src.core.notifier import notifier
from src.core.state_manager import state_manager

class AlpacaExecutor:
    def __init__(self):
        self.client = TradingClient(
            api_key=os.getenv("ALPACA_API_KEY"),
            secret_key=os.getenv("ALPACA_SECRET_KEY"),
            paper=os.getenv("ALPACA_PAPER", "true").lower() == "true"
        )

    def place_stock_order(self, symbol, qty, side="buy"):
        """Place a stock/ETF order for Sector Rotation or Value Investing."""
        order_side = OrderSide.BUY if side == "buy" else OrderSide.SELL
        
        request = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=order_side,
            time_in_force=TimeInForce.GTC
        )
        
        try:
            order = self.client.submit_order(order_data=request)
            msg = f"Alpaca Order Submitted: {side} {qty} {symbol}"
            notifier.notify_telegram(msg)
            # State will be updated via a separate sync process or poll
            return order
        except Exception as e:
            notifier.notify_bark("Alpaca Error", str(e))
            return None
