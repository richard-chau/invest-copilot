import polars as pl
from .base import LogicKernel

class ZeroDteKernel(LogicKernel):
    """
    Short Term: 0DTE Options Spikes.
    Logic: Signal based on ATR (Volatility) spikes for quick entry/exit.
    """
    def __init__(self, atr_multiplier=3.0, window=14):
        self.atr_multiplier = atr_multiplier
        self.window = window

    def calculate_signals(self, df: pl.DataFrame) -> pl.DataFrame:
        # Simplified ATR-based logic for MVP
        res = df.with_columns([
            (pl.col("high") - pl.col("low")).alias("tr")
        ])
        
        res = res.with_columns([
            pl.col("tr").rolling_mean(window_size=self.window).over("symbol").alias("atr")
        ])
        
        # Signal: 1 if current candle range > 3x ATR
        res = res.with_columns([
            (pl.when(pl.col("tr") > pl.col("atr") * self.atr_multiplier)
             .then(1.0)
             .otherwise(0.0)).alias("signal")
        ])
        
        return res

    def get_required_columns(self) -> list:
        return ["timestamp", "symbol", "high", "low", "close"]
