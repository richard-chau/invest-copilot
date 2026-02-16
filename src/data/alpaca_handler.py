import os
import polars as pl
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

class AlpacaHandler:
    def __init__(self):
        self.client = StockHistoricalDataClient(
            api_key=os.getenv("ALPACA_API_KEY"),
            secret_key=os.getenv("ALPACA_SECRET_KEY")
        )

    def fetch_historical_bars(self, symbols, days=365):
        """Fetch historical data and return as Polars DataFrame."""
        end = datetime.now()
        start = end - timedelta(days=days)
        
        request_params = StockBarsRequest(
            symbol_or_symbols=symbols,
            timeframe=TimeFrame.Day,
            start=start,
            end=end
        )
        
        bars = self.client.get_stock_bars(request_params)
        df_pandas = bars.df
        
        # Convert MultiIndex to columns and then to Polars
        df_pandas = df_pandas.reset_index()
        return pl.from_pandas(df_pandas)

    def save_to_parquet(self, df: pl.DataFrame, filename: str):
        os.makedirs("data", exist_ok=True)
        df.write_parquet(f"data/{filename}")
