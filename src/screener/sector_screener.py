import polars as pl
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
import yaml
from pathlib import Path

from .utils.relative_strength import calculate_rs, detect_rs_divergence, calculate_rs_breakout
from .signals.predictive import (
    aggregate_predictive_signals,
    PredictiveSignal,
    detect_valuation_extreme,
    detect_rs_divergence_signal,
    detect_momentum_exhaustion
)
from .signals.confirmatory import (
    aggregate_confirmatory_signals,
    ConfirmatorySignal,
    detect_rs_breakout as confirm_breakout,
    detect_trend_structure,
    detect_momentum_rank_shift
)
from .signals.internal import (
    detect_internal_rotation,
    detect_leadership_change,
    analyze_all_sectors_internal,
    InternalRotationSignal
)

SECTOR_ETFS = ["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"]


@dataclass
class SectorRotationReport:
    timestamp: datetime
    predictive_signals: List[Dict]
    confirmatory_signals: List[Dict]
    internal_rotations: List[Dict]
    sector_rankings: List[Dict]
    summary: str


class SectorRotationScreener:
    """
    板块轮动Screener
    
    功能:
    1. 预测性信号: 估值极端、RS背离、动量耗竭
    2. 确认性信号: RS突破、趋势结构、动量排名变化
    3. 内部结构分析: 子主题轮动、领导股变化
    """
    
    def __init__(
        self,
        sector_etfs: List[str] = None,
        benchmark: str = "SPY",
        lookback_days: int = 252
    ):
        self.sector_etfs = sector_etfs or SECTOR_ETFS
        self.benchmark = benchmark
        self.lookback_days = lookback_days
        self._config = self._load_config()
    
    def _load_config(self) -> Dict:
        config_path = Path(__file__).parent / "config" / "subthemes.yaml"
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return {}
    
    def analyze(
        self,
        price_df: pl.DataFrame,
        valuation_data: Dict[str, Dict] = None,
        include_internal: bool = True
    ) -> SectorRotationReport:
        """
        执行完整的板块轮动分析
        
        Args:
            price_df: 包含timestamp, symbol, close, volume的DataFrame
            valuation_data: 板块估值数据 {sector: {pe, pe_percentile}}
            include_internal: 是否分析内部结构
            
        Returns:
            SectorRotationReport
        """
        df = self._prepare_data(price_df)
        
        predictive = aggregate_predictive_signals(df, valuation_data)
        confirmatory = aggregate_confirmatory_signals(df)
        
        internal_rotations = []
        if include_internal:
            internal_results = analyze_all_sectors_internal(df, self.sector_etfs)
            for sector, data in internal_results.items():
                if data.get("rotation_signals"):
                    for sig in data["rotation_signals"]:
                        internal_rotations.append({
                            "sector": sig.sector,
                            "from": sig.from_subtheme,
                            "to": sig.to_subtheme,
                            "strength": sig.strength,
                            "description": sig.description
                        })
        
        rankings = self._calculate_rankings(df)
        
        summary = self._generate_summary(predictive, confirmatory, internal_rotations, rankings)
        
        return SectorRotationReport(
            timestamp=df["timestamp"].max(),
            predictive_signals=[asdict(s) for s in predictive],
            confirmatory_signals=[asdict(s) for s in confirmatory],
            internal_rotations=internal_rotations,
            sector_rankings=rankings,
            summary=summary
        )
    
    def _prepare_data(self, price_df: pl.DataFrame) -> pl.DataFrame:
        """准备数据，计算RS等指标"""
        df = price_df.clone()
        
        all_symbols = list(set(self.sector_etfs + [self.benchmark]))
        df = df.filter(pl.col("symbol").is_in(all_symbols))
        
        df = df.sort(["symbol", "timestamp"])
        
        df = calculate_rs(df, benchmark=self.benchmark)
        
        return df
    
    def _calculate_rankings(self, df: pl.DataFrame) -> List[Dict]:
        """计算板块动量排名"""
        df = df.with_columns([
            ((pl.col("close") / pl.col("close").shift(20).over("symbol")) - 1).alias("momentum_20"),
            ((pl.col("close") / pl.col("close").shift(60).over("symbol")) - 1).alias("momentum_60"),
        ])
        
        latest = df.filter(
            pl.col("timestamp") == df["timestamp"].max()
        ).filter(
            pl.col("symbol").is_in(self.sector_etfs)
        )
        
        rankings = []
        for row in latest.iter_rows(named=True):
            sector_name = self._config.get(row["symbol"], {}).get("name", row["symbol"])
            rankings.append({
                "symbol": row["symbol"],
                "name": sector_name,
                "close": row["close"],
                "rs": row.get("RS"),
                "rs_momentum_20": row.get("RS_Momentum_20"),
                "momentum_20": row.get("momentum_20"),
                "momentum_60": row.get("momentum_60")
            })
        
        rankings.sort(key=lambda x: x.get("rs_momentum_20") or 0, reverse=True)
        
        for i, r in enumerate(rankings):
            r["rank"] = i + 1
        
        return rankings
    
    def _generate_summary(
        self,
        predictive: List[PredictiveSignal],
        confirmatory: List[ConfirmatorySignal],
        internal: List[Dict],
        rankings: List[Dict]
    ) -> str:
        """生成摘要报告"""
        lines = []
        
        lines.append("=" * 50)
        lines.append("  板块轮动分析报告")
        lines.append("=" * 50)
        lines.append("")
        
        bearish_predictive = [s for s in predictive if s.direction == "bearish"]
        bullish_predictive = [s for s in predictive if s.direction == "bullish"]
        
        if bearish_predictive:
            lines.append("🔴 预警信号 - 可能反转 (看跌)")
            for s in bearish_predictive[:3]:
                lines.append(f"  • {s.sector}: {s.description}")
            lines.append("")
        
        if bullish_predictive:
            lines.append("🟡 预警信号 - 可能反转 (看涨)")
            for s in bullish_predictive[:3]:
                lines.append(f"  • {s.sector}: {s.description}")
            lines.append("")
        
        bullish_confirmed = [s for s in confirmatory if s.direction == "bullish" and s.confirmed]
        bearish_confirmed = [s for s in confirmatory if s.direction == "bearish"]
        
        if bullish_confirmed:
            lines.append("🟢 确认信号 - 趋势确立 (看涨)")
            for s in bullish_confirmed[:3]:
                lines.append(f"  • {s.sector}: {s.description}")
            lines.append("")
        
        if bearish_confirmed:
            lines.append("🔴 确认信号 - 趋势确立 (看跌)")
            for s in bearish_confirmed[:3]:
                lines.append(f"  • {s.sector}: {s.description}")
            lines.append("")
        
        if internal:
            lines.append("🔄 内部轮动信号")
            for r in internal[:3]:
                lines.append(f"  • {r['sector']}: {r['description']}")
            lines.append("")
        
        if rankings:
            lines.append("📊 板块动量排名 (Top 5)")
            for r in rankings[:5]:
                rs_mom = r.get("rs_momentum_20")
                rs_mom_str = f"{rs_mom:.1%}" if rs_mom else "N/A"
                lines.append(f"  {r['rank']}. {r['name']} ({r['symbol']}): RS动量 {rs_mom_str}")
        
        return "\n".join(lines)
    
    def get_top_sectors(self, df: pl.DataFrame, top_n: int = 3) -> List[str]:
        """获取动量最强的Top N板块"""
        df = self._prepare_data(df)
        rankings = self._calculate_rankings(df)
        return [r["symbol"] for r in rankings[:top_n]]
    
    def get_rotation_candidates(
        self,
        df: pl.DataFrame,
        valuation_data: Dict[str, Dict] = None
    ) -> Dict:
        """
        获取轮动候选
        
        Returns:
            {
                "exit_candidates": [...],  # 建议退出的板块
                "enter_candidates": [...],  # 建议进入的板块
                "internal_rotation": [...]  # 内部轮动机会
            }
        """
        report = self.analyze(df, valuation_data)
        
        exit_candidates = []
        enter_candidates = []
        
        for sig in report.predictive_signals:
            if sig["direction"] == "bearish" and sig["signal_type"] == "valuation_extreme":
                exit_candidates.append({
                    "sector": sig["sector"],
                    "reason": sig["description"],
                    "strength": sig["strength"]
                })
            elif sig["direction"] == "bullish" and sig["signal_type"] == "valuation_extreme":
                enter_candidates.append({
                    "sector": sig["sector"],
                    "reason": sig["description"],
                    "strength": sig["strength"]
                })
        
        for sig in report.confirmatory_signals:
            if sig["direction"] == "bullish" and sig["confirmed"]:
                enter_candidates.append({
                    "sector": sig["sector"],
                    "reason": sig["description"],
                    "confirmed": True
                })
        
        return {
            "exit_candidates": exit_candidates,
            "enter_candidates": enter_candidates,
            "internal_rotation": report.internal_rotations,
            "timestamp": report.timestamp
        }
