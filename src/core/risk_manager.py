from src.core.notifier import notifier

class RiskManager:
    def __init__(self, max_pos_size=5000, max_daily_loss=-500):
        self.max_pos_size = max_pos_size
        self.max_daily_loss = max_daily_loss

    def validate_order(self, symbol, qty, price, current_daily_pnl):
        """
        Return True if order is safe to execute.
        """
        notional_value = qty * price
        
        # 1. Position Size Check
        if notional_value > self.max_pos_size:
            notifier.notify_bark("Risk Blocked", f"Order {symbol} value ${notional_value} exceeds limit ${self.max_pos_size}")
            return False
            
        # 2. Daily Loss Check
        if current_daily_pnl < self.max_daily_loss:
            notifier.notify_bark("Risk Blocked", f"Daily Loss ${current_daily_pnl} hit circuit breaker.")
            return False
            
        return True

    def get_0dte_exit_config(self):
        """Standard exit rules for 0DTE."""
        return {
            "profit_target": 0.50, # 50% profit
            "stop_loss": -0.30,    # 30% loss
            "hard_exit_time": "15:45" # EST
        }
