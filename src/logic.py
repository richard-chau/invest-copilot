import polars as pl

def sector_rotation(df: pl.DataFrame, top_n=3):
    """
    Medium Term: Sector Rotation.
    Returns the original DF with a 'signal' column (1.0 for top N, 0.0 otherwise).
    """
    return (df.sort("timestamp")
            .with_columns([
                ((pl.col("close") / pl.col("close").shift(20)) - 1).over("symbol").alias("momentum")
            ])
            .with_columns([
                pl.col("momentum").rank(descending=True).over("timestamp").alias("rank")
            ])
            .with_columns([
                (pl.when(pl.col("rank") <= top_n).then(1.0).otherwise(0.0)).alias("signal")
            ]))

def value_invest(df: pl.DataFrame):
    return (df.sort("timestamp")
            .with_columns([
                pl.col("close").rolling_mean(200).over("symbol").alias("ma200")
            ])
            .with_columns([
                (pl.when(pl.col("close") < pl.col("ma200") * 0.9).then(1.0).otherwise(0.0)).alias("signal")
            ]))

def zero_dte_spike(df: pl.DataFrame):
    return (df.sort("timestamp")
            .with_columns([
                (pl.col("high") - pl.col("low")).alias("range"),
                (pl.col("high") - pl.col("low")).rolling_mean(14).over("symbol").alias("atr")
            ])
            .with_columns([
                (pl.when(pl.col("range") > pl.col("atr") * 3).then(1.0).otherwise(0.0)).alias("signal")
            ]))

def backtest_engine(df: pl.DataFrame, strategy_func, initial_capital=10000):
    """
    Vectorized Backtester: Calculates equity curve and metrics.
    """
    # 1. Get full DF with signals
    bt_df = strategy_func(df)
    
    # 2. Calculate daily returns
    bt_df = bt_df.sort(["symbol", "timestamp"]).with_columns([
        (pl.col("close") / pl.col("close").shift(1) - 1).over("symbol").alias("daily_return")
    ]).fill_null(0)
    
    # 3. Strategy return: Use signal from YESTERDAY to get TODAY'S return
    bt_df = bt_df.with_columns([
        (pl.col("signal").shift(1).over("symbol") * pl.col("daily_return")).alias("strat_return")
    ]).fill_null(0)
    
    # 4. Aggregate across all symbols (Equally weighted)
    daily_equity = (bt_df.group_by("timestamp")
                    .agg(pl.col("strat_return").mean().alias("avg_return"))
                    .sort("timestamp")
                    .with_columns([
                        ((pl.col("avg_return") + 1).cum_prod() * initial_capital).alias("equity")
                    ]))
    
    # 5. Metrics
    returns = daily_equity["avg_return"].to_numpy()
    sharpe = (returns.mean() / returns.std() * (252**0.5)) if returns.std() != 0 else 0
    
    equity_list = daily_equity["equity"].to_list()
    mdd = 0
    if equity_list:
        peak = equity_list[0]
        for val in equity_list:
            if val > peak: peak = val
            drawdown = (val - peak) / peak
            if drawdown < mdd: mdd = drawdown
            
    return {
        "sharpe": round(sharpe, 2),
        "mdd": round(mdd * 100, 2),
        "final_equity": round(equity_list[-1], 2) if equity_list else initial_capital,
        "curve": daily_equity.to_dicts()
    }
