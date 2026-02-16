import yaml
from pathlib import Path
from typing import Dict, List, Optional
import polars as pl

def load_subthemes_config() -> Dict:
    """加载子主题配置"""
    config_path = Path(__file__).parent.parent / "config" / "subthemes.yaml"
    
    if not config_path.exists():
        return {}
    
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_all_stocks_from_config() -> List[str]:
    """获取配置中的所有股票代码"""
    config = load_subthemes_config()
    stocks = set()
    
    for sector, data in config.items():
        if "subthemes" in data:
            for subtheme_name, subtheme_data in data["subthemes"].items():
                if "stocks" in subtheme_data:
                    stocks.update(subtheme_data["stocks"])
    
    return list(stocks)


def get_sector_subthemes(sector_etf: str) -> Dict:
    """获取某个板块的子主题分组"""
    config = load_subthemes_config()
    return config.get(sector_etf, {}).get("subthemes", {})


def get_stock_sector_mapping() -> Dict[str, str]:
    """获取股票到板块的映射"""
    config = load_subthemes_config()
    mapping = {}
    
    for sector, data in config.items():
        if "subthemes" in data:
            for subtheme_name, subtheme_data in data["subthemes"].items():
                if "stocks" in subtheme_data:
                    for stock in subtheme_data["stocks"]:
                        mapping[stock] = sector
    
    return mapping


def get_stock_subtheme_mapping() -> Dict[str, List[str]]:
    """获取股票到子主题的映射"""
    config = load_subthemes_config()
    mapping = {}
    
    for sector, data in config.items():
        if "subthemes" in data:
            for subtheme_name, subtheme_data in data["subthemes"].items():
                if "stocks" in subtheme_data:
                    for stock in subtheme_data["stocks"]:
                        if stock not in mapping:
                            mapping[stock] = []
                        mapping[stock].append(f"{sector}:{subtheme_name}")
    
    return mapping


def calculate_subtheme_rs(
    price_df: pl.DataFrame,
    sector_etf: str,
    subtheme_col: str = "subtheme",
    price_col: str = "close",
    benchmark_col: str = "sector_price"
) -> pl.DataFrame:
    """
    计算子主题内各股票相对于板块的相对强度
    
    Args:
        price_df: 包含股票价格的DataFrame
        sector_etf: 板块ETF代码
        
    Returns:
        DataFrame with subtheme RS
    """
    config = load_subthemes_config()
    subthemes = config.get(sector_etf, {}).get("subthemes", {})
    
    results = []
    
    for subtheme_name, subtheme_data in subthemes.items():
        stocks = subtheme_data.get("stocks", [])
        
        for stock in stocks:
            stock_data = price_df.filter(pl.col("symbol") == stock)
            sector_data = price_df.filter(pl.col("symbol") == sector_etf)
            
            if len(stock_data) == 0 or len(sector_data) == 0:
                continue
            
            joined = stock_data.join(
                sector_data.select(["timestamp", "close"]).rename({"close": "sector_close"}),
                on="timestamp",
                how="inner"
            )
            
            if len(joined) == 0:
                continue
            
            joined = joined.with_columns([
                (pl.col("close") / pl.col("sector_close")).alias("rs_to_sector")
            ])
            
            joined = joined.with_columns([
                (pl.col("rs_to_sector") / pl.col("rs_to_sector").shift(20) - 1).alias("rs_momentum_20")
            ])
            
            joined = joined.with_columns([
                pl.lit(subtheme_name).alias("subtheme"),
                pl.lit(sector_etf).alias("sector")
            ])
            
            results.append(joined.select([
                "timestamp", "symbol", "sector", "subtheme", "close", "sector_close", "rs_to_sector", "rs_momentum_20"
            ]))
    
    if results:
        return pl.concat(results)
    return pl.DataFrame()
