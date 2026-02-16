import polars as pl
from abc import ABC, abstractmethod

class LogicKernel(ABC):
    """
    The Single Logic Path: Base class for all strategies.
    Accepts a Polars DataFrame (history or real-time sliding window).
    Returns a Polars DataFrame with signals.
    """
    
    @abstractmethod
    def calculate_signals(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        Input DF: Columns include [timestamp, symbol, open, high, low, close, volume, ...]
        Output DF: Original columns + [signal, confidence]
        """
        pass

    @abstractmethod
    def get_required_columns(self) -> list:
        pass
