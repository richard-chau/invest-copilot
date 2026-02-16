import polars as pl
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class PredictiveSignal:
    signal_type: str
    sector: str
    direction: str
    strength: float
    description: str
    timestamp: datetime
    metadata: Dict = None


def detect_valuation_extreme(
    df: pl.DataFrame,
    valuation_data: Dict[str, Dict],
    low_threshold: float = 0.15,
    high_threshold: float = 0.85
) -> List[PredictiveSignal]:
    """
    检测估值极端信号
    
    Args:
        df: 包含sector, close, timestamp的DataFrame
        valuation_data: {sector: {pe: float, pe_percentile: float}}
        low_threshold: 低估阈值
        high_threshold: 高估阈值
        
    Returns:
        List of PredictiveSignal
    """
    signals = []
    latest = df.filter(
        pl.col("timestamp") == df["timestamp"].max()
    )
    
    for row in latest.iter_rows(named=True):
        sector = row["symbol"]
        if sector not in valuation_data:
            continue
        
        val_data = valuation_data[sector]
        pe_pct = val_data.get("pe_percentile", 0.5)
        
        if pe_pct >= high_threshold:
            signals.append(PredictiveSignal(
                signal_type="valuation_extreme",
                sector=sector,
                direction="bearish",
                strength=pe_pct,
                description=f"估值过高 (PE分位: {pe_pct:.1%})",
                timestamp=row["timestamp"],
                metadata={"pe_percentile": pe_pct, "pe": val_data.get("pe")}
            ))
        elif pe_pct <= low_threshold:
            signals.append(PredictiveSignal(
                signal_type="valuation_extreme",
                sector=sector,
                direction="bullish",
                strength=1 - pe_pct,
                description=f"估值过低 (PE分位: {pe_pct:.1%})",
                timestamp=row["timestamp"],
                metadata={"pe_percentile": pe_pct, "pe": val_data.get("pe")}
            ))
    
    return signals


def detect_rs_divergence_signal(
    df: pl.DataFrame,
    lookback: int = 60,
    threshold: float = 0.03
) -> List[PredictiveSignal]:
    """
    检测RS背离信号
    
    底背离: 价格新低但RS不新低 -> 看涨
    顶背离: 价格新高但RS不新高 -> 看跌
    """
    signals = []
    
    required_cols = ["symbol", "timestamp", "close", "RS"]
    if not all(c in df.columns for c in required_cols):
        return signals
    
    df = df.sort(["symbol", "timestamp"])
    
    for symbol in df["symbol"].unique().to_list():
        symbol_df = df.filter(pl.col("symbol") == symbol)
        
        if len(symbol_df) < lookback:
            continue
        
        recent = symbol_df.tail(lookback)
        
        price_min_idx = recent["close"].arg_min()
        price_max_idx = recent["close"].arg_max()
        rs_min_idx = recent["RS"].arg_min()
        rs_max_idx = recent["RS"].arg_max()
        
        current_price = recent["close"].tail(1).item()
        current_rs = recent["RS"].tail(1).item()
        
        price_low = recent["close"].min()
        price_high = recent["close"].max()
        rs_low = recent["RS"].min()
        rs_high = recent["RS"].max()
        
        if price_low and rs_low:
            price_at_low = abs(current_price - price_low) / price_low
            rs_at_low = abs(current_rs - rs_low) / rs_low
            
            if price_at_low < threshold and rs_at_low > threshold * 2:
                signals.append(PredictiveSignal(
                    signal_type="rs_divergence",
                    sector=symbol,
                    direction="bullish",
                    strength=rs_at_low,
                    description=f"RS底背离: 价格接近新低但RS较强",
                    timestamp=recent["timestamp"].tail(1).item(),
                    metadata={"price_from_low": price_at_low, "rs_from_low": rs_at_low}
                ))
        
        if price_high and rs_high:
            price_at_high = abs(current_price - price_high) / price_high
            rs_at_high = abs(current_rs - rs_high) / rs_high
            
            if price_at_high < threshold and rs_at_high > threshold * 2:
                signals.append(PredictiveSignal(
                    signal_type="rs_divergence",
                    sector=symbol,
                    direction="bearish",
                    strength=rs_at_high,
                    description=f"RS顶背离: 价格接近新高但RS较弱",
                    timestamp=recent["timestamp"].tail(1).item(),
                    metadata={"price_from_high": price_at_high, "rs_from_high": rs_at_high}
                ))
    
    return signals


def detect_momentum_exhaustion(
    df: pl.DataFrame,
    lookback: int = 20,
    extreme_threshold: float = 0.3
) -> List[PredictiveSignal]:
    """
    检测动量耗竭信号
    
    当板块动量达到极端值时，往往预示反转
    """
    signals = []
    
    if "RS_Momentum_20" not in df.columns:
        df = df.with_columns([
            (pl.col("RS") / pl.col("RS").shift(20).over("symbol") - 1).alias("RS_Momentum_20")
        ])
    
    latest = df.filter(
        pl.col("timestamp") == df["timestamp"].max()
    )
    
    for row in latest.iter_rows(named=True):
        rs_mom = row.get("RS_Momentum_20")
        if rs_mom is None:
            continue
        
        if rs_mom > extreme_threshold:
            signals.append(PredictiveSignal(
                signal_type="momentum_exhaustion",
                sector=row["symbol"],
                direction="bearish",
                strength=rs_mom,
                description=f"动量过度买入 (RS动量: {rs_mom:.1%})",
                timestamp=row["timestamp"],
                metadata={"rs_momentum": rs_mom}
            ))
        elif rs_mom < -extreme_threshold:
            signals.append(PredictiveSignal(
                signal_type="momentum_exhaustion",
                sector=row["symbol"],
                direction="bullish",
                strength=abs(rs_mom),
                description=f"动量过度卖出 (RS动量: {rs_mom:.1%})",
                timestamp=row["timestamp"],
                metadata={"rs_momentum": rs_mom}
            ))
    
    return signals


def aggregate_predictive_signals(
    df: pl.DataFrame,
    valuation_data: Dict[str, Dict] = None
) -> List[PredictiveSignal]:
    """
    聚合所有预测性信号
    """
    all_signals = []
    
    if valuation_data:
        all_signals.extend(detect_valuation_extreme(df, valuation_data))
    
    all_signals.extend(detect_rs_divergence_signal(df))
    all_signals.extend(detect_momentum_exhaustion(df))
    
    all_signals.sort(key=lambda x: x.strength, reverse=True)
    
    return all_signals
