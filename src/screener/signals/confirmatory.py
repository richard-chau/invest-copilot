import polars as pl
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class ConfirmatorySignal:
    signal_type: str
    sector: str
    direction: str
    strength: float
    description: str
    timestamp: datetime
    confirmed: bool
    metadata: Dict = None


def detect_rs_breakout(
    df: pl.DataFrame,
    ma_period: int = 50,
    volume_threshold: float = 1.5
) -> List[ConfirmatorySignal]:
    """
    检测RS突破信号
    
    看涨: RS向上突破MA
    看跌: RS向下跌破MA
    """
    signals = []
    
    required_cols = ["symbol", "timestamp", "close", "RS"]
    if not all(c in df.columns for c in required_cols):
        return signals
    
    df = df.sort(["symbol", "timestamp"])
    
    df = df.with_columns([
        pl.col("RS").rolling_mean(window_size=ma_period).over("symbol").alias(f"RS_MA{ma_period}")
    ])
    
    if "volume" in df.columns:
        df = df.with_columns([
            pl.col("volume").rolling_mean(window_size=20).over("symbol").alias("volume_ma")
        ])
        df = df.with_columns([
            (pl.col("volume") / pl.col("volume_ma")).alias("volume_ratio")
        ])
    
    for symbol in df["symbol"].unique().to_list():
        symbol_df = df.filter(pl.col("symbol") == symbol)
        
        if len(symbol_df) < ma_period + 1:
            continue
        
        latest = symbol_df.tail(2)
        rows = latest.iter_rows(named=True)
        rows_list = list(rows)
        
        if len(rows_list) < 2:
            continue
        
        prev_row = rows_list[0]
        curr_row = rows_list[1]
        
        rs_col = "RS"
        ma_col = f"RS_MA{ma_period}"
        
        if prev_row[ma_col] is None or curr_row[ma_col] is None:
            continue
        
        prev_above = prev_row[rs_col] > prev_row[ma_col]
        curr_above = curr_row[rs_col] > curr_row[ma_col]
        
        volume_confirmed = False
        if "volume_ratio" in df.columns and curr_row.get("volume_ratio"):
            volume_confirmed = curr_row["volume_ratio"] > volume_threshold
        
        if not prev_above and curr_above:
            signals.append(ConfirmatorySignal(
                signal_type="rs_breakout",
                sector=symbol,
                direction="bullish",
                strength=curr_row[rs_col] / curr_row[ma_col] - 1,
                description=f"RS向上突破{ma_period}日均线" + (" (放量确认)" if volume_confirmed else ""),
                timestamp=curr_row["timestamp"],
                confirmed=volume_confirmed,
                metadata={"rs": curr_row[rs_col], "rs_ma": curr_row[ma_col]}
            ))
        
        if prev_above and not curr_above:
            signals.append(ConfirmatorySignal(
                signal_type="rs_breakout",
                sector=symbol,
                direction="bearish",
                strength=curr_row[ma_col] / curr_row[rs_col] - 1,
                description=f"RS向下跌破{ma_period}日均线",
                timestamp=curr_row["timestamp"],
                confirmed=True,
                metadata={"rs": curr_row[rs_col], "rs_ma": curr_row[ma_col]}
            ))
    
    return signals


def detect_trend_structure(
    df: pl.DataFrame,
    lookback: int = 50
) -> List[ConfirmatorySignal]:
    """
    检测趋势结构
    
    上升趋势: 高点抬高 + 低点抬高
    下降趋势: 高点降低 + 低点降低
    """
    signals = []
    
    required_cols = ["symbol", "timestamp", "close"]
    if not all(c in df.columns for c in required_cols):
        return signals
    
    df = df.sort(["symbol", "timestamp"])
    
    for symbol in df["symbol"].unique().to_list():
        symbol_df = df.filter(pl.col("symbol") == symbol)
        
        if len(symbol_df) < lookback:
            continue
        
        recent = symbol_df.tail(lookback)
        closes = recent["close"].to_list()
        
        half = lookback // 2
        first_half = closes[:half]
        second_half = closes[half:]
        
        first_high = max(first_half)
        first_low = min(first_half)
        second_high = max(second_half)
        second_low = min(second_half)
        
        current = closes[-1]
        timestamp = recent["timestamp"].tail(1).item()
        
        higher_high = second_high > first_high
        higher_low = second_low > first_low
        lower_high = second_high < first_high
        lower_low = second_low < first_low
        
        if higher_high and higher_low:
            strength = (second_high - first_high) / first_high
            signals.append(ConfirmatorySignal(
                signal_type="trend_structure",
                sector=symbol,
                direction="bullish",
                strength=strength,
                description=f"上升趋势确立 (HH+HL)",
                timestamp=timestamp,
                confirmed=True,
                metadata={"higher_high": True, "higher_low": True}
            ))
        elif lower_high and lower_low:
            strength = (first_high - second_high) / first_high
            signals.append(ConfirmatorySignal(
                signal_type="trend_structure",
                sector=symbol,
                direction="bearish",
                strength=strength,
                description=f"下降趋势确立 (LH+LL)",
                timestamp=timestamp,
                confirmed=True,
                metadata={"lower_high": True, "lower_low": True}
            ))
    
    return signals


def detect_momentum_rank_shift(
    df: pl.DataFrame,
    lookback: int = 20,
    rank_threshold: int = 3
) -> List[ConfirmatorySignal]:
    """
    检测动量排名变化
    
    进入Top N: 强势确认
    跌出Top N: 弱势确认
    """
    signals = []
    
    df = df.sort(["symbol", "timestamp"])
    
    df = df.with_columns([
        ((pl.col("close") / pl.col("close").shift(lookback).over("symbol")) - 1).alias("momentum")
    ])
    
    df = df.with_columns([
        pl.col("momentum").rank(descending=True).over("timestamp").alias("momentum_rank")
    ])
    
    for symbol in df["symbol"].unique().to_list():
        symbol_df = df.filter(pl.col("symbol") == symbol)
        
        if len(symbol_df) < 2:
            continue
        
        latest = symbol_df.tail(2)
        rows = list(latest.iter_rows(named=True))
        
        if len(rows) < 2:
            continue
        
        prev_rank = rows[0].get("momentum_rank")
        curr_rank = rows[1].get("momentum_rank")
        
        if prev_rank is None or curr_rank is None:
            continue
        
        if prev_rank > rank_threshold and curr_rank <= rank_threshold:
            signals.append(ConfirmatorySignal(
                signal_type="momentum_rank_shift",
                sector=symbol,
                direction="bullish",
                strength=prev_rank - curr_rank,
                description=f"进入动量Top{rank_threshold} (排名: {prev_rank:.0f} -> {curr_rank:.0f})",
                timestamp=rows[1]["timestamp"],
                confirmed=True,
                metadata={"prev_rank": prev_rank, "curr_rank": curr_rank}
            ))
        elif prev_rank <= rank_threshold and curr_rank > rank_threshold:
            signals.append(ConfirmatorySignal(
                signal_type="momentum_rank_shift",
                sector=symbol,
                direction="bearish",
                strength=curr_rank - prev_rank,
                description=f"跌出动量Top{rank_threshold} (排名: {prev_rank:.0f} -> {curr_rank:.0f})",
                timestamp=rows[1]["timestamp"],
                confirmed=True,
                metadata={"prev_rank": prev_rank, "curr_rank": curr_rank}
            ))
    
    return signals


def aggregate_confirmatory_signals(
    df: pl.DataFrame,
    ma_period: int = 50
) -> List[ConfirmatorySignal]:
    """
    聚合所有确认性信号
    """
    all_signals = []
    
    all_signals.extend(detect_rs_breakout(df, ma_period))
    all_signals.extend(detect_trend_structure(df))
    all_signals.extend(detect_momentum_rank_shift(df))
    
    all_signals.sort(key=lambda x: x.strength, reverse=True)
    
    return all_signals
