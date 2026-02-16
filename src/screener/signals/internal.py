import polars as pl
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
import yaml
from pathlib import Path

@dataclass
class InternalRotationSignal:
    sector: str
    from_subtheme: str
    to_subtheme: str
    from_stocks: List[str]
    to_stocks: List[str]
    from_rs_change: float
    to_rs_change: float
    strength: float
    description: str
    timestamp: datetime


def load_subthemes_config() -> Dict:
    """加载子主题配置"""
    config_path = Path(__file__).parent.parent / "config" / "subthemes.yaml"
    
    if not config_path.exists():
        return {}
    
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def calculate_subtheme_rs(
    price_df: pl.DataFrame,
    sector_etf: str,
    subthemes: Dict,
    lookback: int = 20
) -> pl.DataFrame:
    """
    计算子主题内各股票的相对强度
    
    Returns:
        DataFrame with columns: subtheme, stock, rs_to_sector, rs_momentum
    """
    sector_prices = price_df.filter(pl.col("symbol") == sector_etf)
    
    if len(sector_prices) == 0:
        return pl.DataFrame()
    
    results = []
    
    for subtheme_name, subtheme_data in subthemes.items():
        stocks = subtheme_data.get("stocks", [])
        
        for stock in stocks:
            stock_prices = price_df.filter(pl.col("symbol") == stock)
            
            if len(stock_prices) == 0:
                continue
            
            joined = stock_prices.join(
                sector_prices.select(["timestamp", "close"]).rename({"close": "sector_close"}),
                on="timestamp",
                how="inner"
            )
            
            if len(joined) == 0:
                continue
            
            joined = joined.with_columns([
                (pl.col("close") / pl.col("sector_close")).alias("rs_to_sector")
            ])
            
            joined = joined.with_columns([
                (pl.col("rs_to_sector") / pl.col("rs_to_sector").shift(lookback) - 1).alias("rs_momentum")
            ])
            
            latest = joined.tail(1)
            
            if len(latest) > 0:
                row = latest.row(0, named=True)
                results.append({
                    "subtheme": subtheme_name,
                    "stock": stock,
                    "rs_to_sector": row.get("rs_to_sector"),
                    "rs_momentum": row.get("rs_momentum", 0),
                    "timestamp": row.get("timestamp")
                })
    
    if results:
        return pl.DataFrame(results)
    return pl.DataFrame()


def detect_internal_rotation(
    price_df: pl.DataFrame,
    sector_etf: str,
    threshold: float = 0.05
) -> List[InternalRotationSignal]:
    """
    检测板块内部的子主题轮动
    
    例如: 半导体内部从算力轮动到存储
    """
    signals = []
    
    config = load_subthemes_config()
    sector_config = config.get(sector_etf, {})
    subthemes = sector_config.get("subthemes", {})
    
    if not subthemes:
        return signals
    
    subtheme_rs = calculate_subtheme_rs(price_df, sector_etf, subthemes)
    
    if len(subtheme_rs) == 0:
        return signals
    
    subtheme_avg = subtheme_rs.group_by("subtheme").agg([
        pl.col("rs_momentum").mean().alias("avg_rs_momentum")
    ]).sort("avg_rs_momentum", descending=True)
    
    if len(subtheme_avg) < 2:
        return signals
    
    top_subtheme = subtheme_avg.row(0, named=True)
    bottom_subtheme = subtheme_avg.row(-1, named=True)
    
    top_momentum = top_subtheme["avg_rs_momentum"] or 0
    bottom_momentum = bottom_subtheme["avg_rs_momentum"] or 0
    
    momentum_diff = top_momentum - bottom_momentum
    
    if momentum_diff > threshold:
        top_stocks = subtheme_rs.filter(
            pl.col("subtheme") == top_subtheme["subtheme"]
        )["stock"].unique().to_list()
        
        bottom_stocks = subtheme_rs.filter(
            pl.col("subtheme") == bottom_subtheme["subtheme"]
        )["stock"].unique().to_list()
        
        signals.append(InternalRotationSignal(
            sector=sector_etf,
            from_subtheme=bottom_subtheme["subtheme"],
            to_subtheme=top_subtheme["subtheme"],
            from_stocks=bottom_stocks,
            to_stocks=top_stocks,
            from_rs_change=bottom_momentum,
            to_rs_change=top_momentum,
            strength=momentum_diff,
            description=f"{sector_config.get('name', sector_etf)}: {bottom_subtheme['subtheme']} -> {top_subtheme['subtheme']}",
            timestamp=subtheme_rs["timestamp"].max()
        ))
    
    return signals


def detect_leadership_change(
    price_df: pl.DataFrame,
    sector_etf: str,
    top_n: int = 3,
    lookback: int = 20
) -> Dict:
    """
    检测板块内部领导股变化
    
    领导股走弱 + 落后股走强 = 可能的反转信号
    """
    config = load_subthemes_config()
    sector_config = config.get(sector_etf, {})
    subthemes = sector_config.get("subthemes", {})
    
    if not subthemes:
        return {}
    
    all_stocks = []
    for subtheme_data in subthemes.values():
        all_stocks.extend(subtheme_data.get("stocks", []))
    
    all_stocks = list(set(all_stocks))
    stock_prices = price_df.filter(pl.col("symbol").is_in(all_stocks))
    
    if len(stock_prices) == 0:
        return {}
    
    sector_prices = price_df.filter(pl.col("symbol") == sector_etf)
    
    stock_rs = []
    for stock in all_stocks:
        sp = stock_prices.filter(pl.col("symbol") == stock)
        joined = sp.join(
            sector_prices.select(["timestamp", "close"]).rename({"close": "sector_close"}),
            on="timestamp",
            how="inner"
        )
        
        if len(joined) > lookback:
            joined = joined.with_columns([
                (pl.col("close") / pl.col("sector_close")).alias("rs")
            ])
            latest = joined.tail(lookback)
            
            first_half = latest.head(lookback // 2)
            second_half = latest.tail(lookback // 2)
            
            first_rs = first_half["rs"].mean()
            second_rs = second_half["rs"].mean()
            
            if first_rs and second_rs:
                rs_change = (second_rs - first_rs) / first_rs
                stock_rs.append({
                    "stock": stock,
                    "rs": second_rs,
                    "rs_change": rs_change
                })
    
    if not stock_rs:
        return {}
    
    stock_rs_df = pl.DataFrame(stock_rs).sort("rs_change", descending=True)
    
    leaders = stock_rs_df.head(top_n)
    laggards = stock_rs_df.tail(top_n)
    
    leader_avg_change = leaders["rs_change"].mean()
    laggard_avg_change = laggards["rs_change"].mean()
    
    result = {
        "sector": sector_etf,
        "sector_name": sector_config.get("name", sector_etf),
        "leaders": leaders["stock"].to_list(),
        "laggards": laggards["stock"].to_list(),
        "leader_avg_rs_change": leader_avg_change,
        "laggard_avg_rs_change": laggard_avg_change,
        "leadership_weakening": leader_avg_change < 0 and laggard_avg_change > 0,
        "potential_rotation": leader_avg_change < laggard_avg_change
    }
    
    return result


def analyze_all_sectors_internal(
    price_df: pl.DataFrame,
    sector_etfs: List[str]
) -> Dict:
    """
    分析所有板块的内部结构
    """
    results = {}
    
    for sector in sector_etfs:
        rotation_signals = detect_internal_rotation(price_df, sector)
        leadership = detect_leadership_change(price_df, sector)
        
        results[sector] = {
            "rotation_signals": rotation_signals,
            "leadership": leadership
        }
    
    return results
