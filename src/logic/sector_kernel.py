import polars as pl
from .base import LogicKernel

class SectorKernel(LogicKernel):
    """
    Medium Term: Sector Rotation.
    Logic: Buy the top N sectors with strongest 20-day momentum.
    """
    def __init__(self, top_n=3, lookback=20):
        self.top_n = top_n
        self.lookback = lookback

    def calculate_signals(self, df: pl.DataFrame) -> pl.DataFrame:
        # Calculate momentum: (current_close / close_20_days_ago) - 1
        # df assumed to be sorted by timestamp
        
        # Vectorized calculation using Polars
        res = df.with_columns([
            ((pl.col("close") / pl.col("close").shift(self.lookback)) - 1).over("symbol").alias("momentum")
        ])
        
        # Rank within each timestamp
        res = res.with_columns([
            pl.col("momentum").rank(descending=True).over("timestamp").alias("rank")
        ])
        
        # Signal: 1 if rank <= Top N, else 0
        res = res.with_columns([
            (pl.when(pl.col("rank") <= self.top_n)
             .then(1.0)
             .otherwise(0.0)).alias("signal")
        ])
        
        return res

    def get_required_columns(self) -> list:
        return ["timestamp", "symbol", "close"]
