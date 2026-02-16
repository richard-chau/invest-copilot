import polars as pl
import numpy as np
from typing import Optional

def calculate_rs(
    price_df: pl.DataFrame,
    symbol_col: str = "symbol",
    price_col: str = "close",
    timestamp_col: str = "timestamp",
    benchmark: str = "SPY",
    ma_periods: list = [20, 50, 200]
) -> pl.DataFrame:
    """
    计算相对强度(Relative Strength)
    
    RS = Symbol Price / Benchmark Price
    
    Args:
        price_df: 包含symbol, close, timestamp的DataFrame
        benchmark: 基准标的，默认SPY
        ma_periods: 计算RS均线的周期
        
    Returns:
        DataFrame with RS, RS_MA columns
    """
    df = price_df.clone()
    
    benchmark_df = df.filter(pl.col(symbol_col) == benchmark).select([
        pl.col(timestamp_col),
        pl.col(price_col).alias("benchmark_close")
    ])
    
    df = df.filter(pl.col(symbol_col) != benchmark)
    
    result = df.join(
        benchmark_df,
        on=timestamp_col,
        how="inner"
    )
    
    result = result.with_columns([
        (pl.col(price_col) / pl.col("benchmark_close")).alias("RS")
    ])
    
    for period in ma_periods:
        result = result.with_columns([
            pl.col("RS").rolling_mean(window_size=period).over(symbol_col).alias(f"RS_MA{period}")
        ])
    
    result = result.with_columns([
        (pl.col("RS") / pl.col("RS").shift(20).over(symbol_col) - 1).alias("RS_Momentum_20")
    ])
    
    result = result.drop(["benchmark_close"])
    
    return result


def detect_rs_divergence(
    df: pl.DataFrame,
    price_col: str = "close",
    rs_col: str = "RS",
    lookback: int = 60,
    threshold: float = 0.02
) -> pl.DataFrame:
    """
    检测RS背离
    
    底背离: 价格新低但RS不新低 (看涨信号)
    顶背离: 价格新高但RS不新高 (看跌信号)
    
    Args:
        df: 包含price和RS的DataFrame
        lookback: 回看窗口
        threshold: 背离判定阈值
        
    Returns:
        DataFrame with divergence signals
    """
    df = df.clone()
    
    df = df.with_columns([
        pl.col(price_col).rolling_min(window_size=lookback).over("symbol").alias("price_low"),
        pl.col(price_col).rolling_max(window_size=lookback).over("symbol").alias("price_high"),
        pl.col(rs_col).rolling_min(window_size=lookback).over("symbol").alias("rs_low"),
        pl.col(rs_col).rolling_max(window_size=lookback).over("symbol").alias("rs_high"),
    ])
    
    df = df.with_columns([
        (pl.col(price_col) / pl.col("price_low") - 1).alias("price_from_low"),
        (pl.col(price_col) / pl.col("price_high") - 1).alias("price_from_high"),
        (pl.col(rs_col) / pl.col("rs_low") - 1).alias("rs_from_low"),
        (pl.col(rs_col) / pl.col("rs_high") - 1).alias("rs_from_high"),
    ])
    
    df = df.with_columns([
        pl.when(
            (pl.col("price_from_low").abs() < threshold) & 
            (pl.col("rs_from_low") > threshold)
        ).then(1).otherwise(0).alias("bullish_divergence"),
        
        pl.when(
            (pl.col("price_from_high").abs() < threshold) & 
            (pl.col("rs_from_high") < -threshold)
        ).then(-1).otherwise(0).alias("bearish_divergence"),
    ])
    
    df = df.drop(["price_low", "price_high", "rs_low", "rs_high",
                  "price_from_low", "price_from_high", "rs_from_low", "rs_from_high"])
    
    return df


def calculate_rs_breakout(
    df: pl.DataFrame,
    rs_col: str = "RS",
    ma_col: str = "RS_MA50",
    volume_col: str = "volume",
    volume_ma_period: int = 20,
    volume_threshold: float = 1.5
) -> pl.DataFrame:
    """
    检测RS突破信号
    
    看涨突破: RS向上突破MA且放量
    看跌突破: RS向下跌破MA
    
    Args:
        df: DataFrame
        rs_col: RS列名
        ma_col: RS均线列名
        volume_threshold: 放量阈值(相对均量的倍数)
        
    Returns:
        DataFrame with breakout signals
    """
    df = df.clone()
    
    if volume_col in df.columns:
        df = df.with_columns([
            pl.col(volume_col).rolling_mean(window_size=volume_ma_period).over("symbol").alias("volume_ma")
        ])
        
        df = df.with_columns([
            (pl.col(volume_col) / pl.col("volume_ma")).alias("volume_ratio")
        ])
    
    df = df.with_columns([
        (pl.col(rs_col) > pl.col(ma_col)).alias("rs_above_ma"),
        (pl.col(rs_col).shift(1).over("symbol") <= pl.col(ma_col).shift(1).over("symbol")).alias("rs_was_below_ma")
    ])
    
    df = df.with_columns([
        pl.when(
            pl.col("rs_above_ma") & pl.col("rs_was_below_ma")
        ).then(1).otherwise(0).alias("rs_breakout_up"),
        
        pl.when(
            ~pl.col("rs_above_ma") & ~pl.col("rs_was_below_ma")
        ).then(-1).otherwise(0).alias("rs_breakout_down"),
    ])
    
    if "volume_ratio" in df.columns:
        df = df.with_columns([
            pl.when(
                (pl.col("rs_breakout_up") == 1) & (pl.col("volume_ratio") > volume_threshold)
            ).then(1).otherwise(0).alias("rs_breakout_confirmed")
        ])
    
    df = df.drop(["rs_above_ma", "rs_was_below_ma"])
    
    return df
