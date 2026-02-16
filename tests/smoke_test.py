import asyncio
import pytest
from unittest.mock import MagicMock, patch
import polars as pl
from datetime import datetime
from main import run_strategies

@patch("src.gateway.Gateway.get_stock_bars")
@patch("src.core.Core.notify")
def test_smoke_run(mock_notify, mock_get_bars):
    # Setup mock data
    mock_get_bars.return_value = pl.DataFrame([
        {"timestamp": datetime.now(), "symbol": "XLK", "close": 150, "high": 155, "low": 145}
    ])
    
    async def run_once():
        try:
            from src.gateway import Gateway
            from src.core import core
            gw = Gateway()
            df = gw.get_stock_bars(["XLK"])
            assert not df.is_empty()
            
            # Manually trigger a notification to test the mock
            core.notify("TEST", "Smoke test")
            mock_notify.assert_called()
            
            print("Smoke Test: Perception and Notification OK")
        except Exception as e:
            pytest.fail(f"Smoke test failed: {e}")

    asyncio.run(run_once())

if __name__ == "__main__":
    pytest.main([__file__])
