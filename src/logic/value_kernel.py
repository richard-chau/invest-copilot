import polars as pl
from .base import LogicKernel

class ValueKernel(LogicKernel):
    """
    Long Term: Value Investing.
    Logic: Buy when price is significantly below 200-day MA (Mean Reversion / Undervalued).
    """
    def __init__(self, threshold=-0.1):
        self.threshold = threshold

    def calculate_signals(self, df: pl.DataFrame) -> pl.DataFrame:
        res = df.with_columns([
            pl.col("close").rolling_mean(window_size=200).over("symbol").alias("ma200")
        ])
        
        res = res.with_columns([
            ((pl.col("close") / pl.col("ma200")) - 1).alias("dev_ma200")
        ])
        
        # Signal: 1 if price is > 10% below MA200
        res = res.with_columns([
            (pl.when(pl.col("dev_ma200") < self.threshold)
             .then(1.0)
             .otherwise(0.0)).alias("signal")
        ])
        
        return res

    def get_required_columns(self) -> list:
        return ["timestamp", "symbol", "close"]
