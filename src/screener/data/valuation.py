import polars as pl
from typing import Optional, Dict
from datetime import datetime, timedelta
import json

try:
    from openbb import obb
    HAS_OPENBB = True
except ImportError:
    HAS_OPENBB = False

def get_pe_ratio(symbol: str) -> Optional[float]:
    """获取PE比率"""
    if not HAS_OPENBB:
        return None
    try:
        data = obb.equity.fundamental.metrics(symbol=symbol, provider="yfinance")
        if data and hasattr(data, 'results') and data.results:
            return data.results[0].get("pe_ratio")
    except Exception:
        pass
    return None


def get_valuation_metrics(symbol: str) -> Dict:
    """
    获取估值指标
    
    Returns:
        dict: {pe, pb, ps, peg, market_cap}
    """
    if not HAS_OPENBB:
        return {}
    
    try:
        data = obb.equity.fundamental.metrics(symbol=symbol, provider="yfinance")
        if data and hasattr(data, 'results') and data.results:
            r = data.results[0]
            return {
                "pe": r.get("pe_ratio"),
                "pb": r.get("price_to_book"),
                "ps": r.get("price_to_sales"),
                "peg": r.get("peg_ratio"),
                "market_cap": r.get("market_cap"),
            }
    except Exception:
        pass
    
    return {}


def calculate_percentile(current_value: float, historical_values: list) -> float:
    """
    计算当前值在历史分布中的分位数
    
    Args:
        current_value: 当前值
        historical_values: 历史值列表
        
    Returns:
        分位数 (0-1)
    """
    if not historical_values:
        return 0.5
    
    sorted_values = sorted(historical_values)
    count = sum(1 for v in sorted_values if v <= current_value)
    return count / len(sorted_values)


def get_sector_valuation_percentile(
    sector_etf: str,
    current_pe: float,
    lookback_years: int = 5
) -> float:
    """
    获取板块估值分位数
    
    Args:
        sector_etf: 板块ETF代码
        current_pe: 当前PE
        lookback_years: 回看年数
        
    Returns:
        分位数 (0-1)
    """
    return 0.5


def check_valuation_extreme(
    percentile: float,
    low_threshold: float = 0.10,
    high_threshold: float = 0.90
) -> str:
    """
    判断估值极端程度
    
    Args:
        percentile: 当前分位数
        low_threshold: 低估阈值
        high_threshold: 高估阈值
        
    Returns:
        "undervalued" | "overvalued" | "neutral"
    """
    if percentile <= low_threshold:
        return "undervalued"
    elif percentile >= high_threshold:
        return "overvalued"
    return "neutral"


class ValuationCache:
    """估值数据缓存"""
    
    def __init__(self):
        self._cache: Dict[str, Dict] = {}
        self._last_update: Dict[str, datetime] = {}
        self._ttl = timedelta(hours=24)
    
    def get(self, symbol: str) -> Optional[Dict]:
        """获取缓存的估值数据"""
        if symbol not in self._cache:
            return None
        
        if symbol not in self._last_update:
            return None
        
        if datetime.now() - self._last_update[symbol] > self._ttl:
            return None
        
        return self._cache[symbol]
    
    def set(self, symbol: str, data: Dict):
        """设置缓存"""
        self._cache[symbol] = data
        self._last_update[symbol] = datetime.now()
    
    def get_or_fetch(self, symbol: str) -> Dict:
        """获取缓存或重新获取"""
        cached = self.get(symbol)
        if cached:
            return cached
        
        data = get_valuation_metrics(symbol)
        if data:
            self.set(symbol, data)
        return data


valuation_cache = ValuationCache()
