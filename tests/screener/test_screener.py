import pytest
import polars as pl
from datetime import datetime, timedelta
import numpy as np

from src.screener.utils.relative_strength import (
    calculate_rs,
    detect_rs_divergence,
    calculate_rs_breakout
)
from src.screener.signals.predictive import (
    detect_valuation_extreme,
    detect_rs_divergence_signal,
    detect_momentum_exhaustion,
    aggregate_predictive_signals,
    PredictiveSignal
)
from src.screener.signals.confirmatory import (
    detect_rs_breakout,
    detect_trend_structure,
    detect_momentum_rank_shift,
    aggregate_confirmatory_signals,
    ConfirmatorySignal
)
from src.screener.signals.internal import (
    detect_internal_rotation,
    detect_leadership_change,
    load_subthemes_config
)
from src.screener.sector_screener import SectorRotationScreener, SectorRotationReport


def generate_test_price_data(
    num_days: int = 300,
    symbols: list = None,
    seed: int = 42
) -> pl.DataFrame:
    """生成测试用的价格数据"""
    np.random.seed(seed)
    
    if symbols is None:
        symbols = ["SPY", "XLK", "XLF", "XLY", "XLE", "XLV"]
    
    start_date = datetime(2023, 1, 1)
    dates = [start_date + timedelta(days=i) for i in range(num_days)]
    
    data = []
    for symbol in symbols:
        base_price = np.random.uniform(50, 200)
        prices = [base_price]
        
        for _ in range(num_days - 1):
            change = np.random.normal(0.0005, 0.02)
            new_price = prices[-1] * (1 + change)
            prices.append(max(new_price, 1))
        
        if symbol == "SPY":
            trend = np.linspace(0, 0.1, num_days)
            prices = [p * (1 + t) for p, t in zip(prices, trend)]
        elif symbol == "XLK":
            trend = np.linspace(0, 0.2, num_days)
            prices = [p * (1 + t) for p, t in zip(prices, trend)]
        elif symbol == "XLF":
            trend = np.linspace(0, -0.05, num_days)
            prices = [p * (1 + t) for p, t in zip(prices, trend)]
        
        for i, (date, price) in enumerate(zip(dates, prices)):
            data.append({
                "timestamp": date,
                "symbol": symbol,
                "open": price * 0.99,
                "high": price * 1.01,
                "low": price * 0.98,
                "close": price,
                "volume": int(np.random.uniform(1000000, 10000000))
            })
    
    return pl.DataFrame(data)


class TestRelativeStrength:
    """RS计算相关测试"""
    
    def test_calculate_rs_basic(self):
        """测试基本RS计算"""
        df = generate_test_price_data(num_days=100)
        result = calculate_rs(df, benchmark="SPY")
        
        assert "RS" in result.columns
        assert "RS_MA20" in result.columns
        assert "RS_MA50" in result.columns
        assert len(result) > 0
    
    def test_calculate_rs_excludes_benchmark(self):
        """测试RS计算排除基准"""
        df = generate_test_price_data(num_days=100)
        result = calculate_rs(df, benchmark="SPY")
        
        symbols = result["symbol"].unique().to_list()
        assert "SPY" not in symbols
    
    def test_calculate_rs_momentum(self):
        """测试RS动量计算"""
        df = generate_test_price_data(num_days=100)
        result = calculate_rs(df, benchmark="SPY")
        
        assert "RS_Momentum_20" in result.columns
        
        non_null = result.filter(pl.col("RS_Momentum_20").is_not_null())
        assert len(non_null) > 0
    
    def test_detect_rs_divergence(self):
        """测试RS背离检测"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        result = detect_rs_divergence(df, lookback=30)
        
        assert "bullish_divergence" in result.columns
        assert "bearish_divergence" in result.columns
    
    def test_calculate_rs_breakout(self):
        """测试RS突破检测"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        result = calculate_rs_breakout(df)
        
        assert "rs_breakout_up" in result.columns
        assert "rs_breakout_down" in result.columns


class TestPredictiveSignals:
    """预测性信号测试"""
    
    def test_detect_valuation_extreme_overvalued(self):
        """测试高估检测"""
        df = generate_test_price_data(num_days=50, symbols=["SPY", "XLK"])
        
        valuation_data = {
            "XLK": {"pe": 35, "pe_percentile": 0.95}
        }
        
        signals = detect_valuation_extreme(df, valuation_data)
        
        assert len(signals) > 0
        assert signals[0].direction == "bearish"
        assert signals[0].sector == "XLK"
    
    def test_detect_valuation_extreme_undervalued(self):
        """测试低估检测"""
        df = generate_test_price_data(num_days=50, symbols=["SPY", "XLF"])
        
        valuation_data = {
            "XLF": {"pe": 8, "pe_percentile": 0.05}
        }
        
        signals = detect_valuation_extreme(df, valuation_data)
        
        assert len(signals) > 0
        assert signals[0].direction == "bullish"
        assert signals[0].sector == "XLF"
    
    def test_detect_momentum_exhaustion(self):
        """测试动量耗竭检测"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        
        signals = detect_momentum_exhaustion(df, extreme_threshold=0.1)
        
        assert isinstance(signals, list)
        for s in signals:
            assert s.signal_type == "momentum_exhaustion"
            assert s.direction in ["bullish", "bearish"]
    
    def test_aggregate_predictive_signals(self):
        """测试预测性信号聚合"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        
        signals = aggregate_predictive_signals(df)
        
        assert isinstance(signals, list)
        for s in signals:
            assert isinstance(s, PredictiveSignal)


class TestConfirmatorySignals:
    """确认性信号测试"""
    
    def test_detect_rs_breakout(self):
        """测试RS突破检测"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        
        signals = detect_rs_breakout(df, ma_period=20)
        
        assert isinstance(signals, list)
        for s in signals:
            assert isinstance(s, ConfirmatorySignal)
            assert s.signal_type == "rs_breakout"
    
    def test_detect_trend_structure(self):
        """测试趋势结构检测"""
        df = generate_test_price_data(num_days=100)
        
        signals = detect_trend_structure(df, lookback=50)
        
        assert isinstance(signals, list)
        for s in signals:
            assert s.signal_type == "trend_structure"
    
    def test_detect_momentum_rank_shift(self):
        """测试动量排名变化检测"""
        df = generate_test_price_data(num_days=100)
        
        signals = detect_momentum_rank_shift(df, lookback=20, rank_threshold=2)
        
        assert isinstance(signals, list)
    
    def test_aggregate_confirmatory_signals(self):
        """测试确认性信号聚合"""
        df = generate_test_price_data(num_days=100)
        df = calculate_rs(df, benchmark="SPY")
        
        signals = aggregate_confirmatory_signals(df)
        
        assert isinstance(signals, list)


class TestInternalAnalysis:
    """内部结构分析测试"""
    
    def test_load_subthemes_config(self):
        """测试配置加载"""
        config = load_subthemes_config()
        
        assert isinstance(config, dict)
        assert "XLK" in config
        assert "subthemes" in config["XLK"]
    
    def test_detect_internal_rotation(self):
        """测试内部轮动检测"""
        symbols = ["SPY", "XLK", "NVDA", "AMD", "MU", "MSFT", "ORCL"]
        df = generate_test_price_data(num_days=100, symbols=symbols)
        
        signals = detect_internal_rotation(df, "XLK", threshold=0.02)
        
        assert isinstance(signals, list)
    
    def test_detect_leadership_change(self):
        """测试领导股变化检测"""
        symbols = ["SPY", "XLK", "NVDA", "AMD", "MU", "MSFT", "ORCL"]
        df = generate_test_price_data(num_days=100, symbols=symbols)
        
        result = detect_leadership_change(df, "XLK", top_n=2)
        
        assert isinstance(result, dict)
        if result:
            assert "sector" in result
            assert "leaders" in result
            assert "laggards" in result


class TestSectorRotationScreener:
    """主Screener测试"""
    
    def test_screener_initialization(self):
        """测试Screener初始化"""
        screener = SectorRotationScreener()
        
        assert len(screener.sector_etfs) == 11
        assert screener.benchmark == "SPY"
    
    def test_screener_analyze(self):
        """测试完整分析"""
        df = generate_test_price_data(num_days=300)
        screener = SectorRotationScreener()
        
        report = screener.analyze(df)
        
        assert isinstance(report, SectorRotationReport)
        assert isinstance(report.predictive_signals, list)
        assert isinstance(report.confirmatory_signals, list)
        assert isinstance(report.sector_rankings, list)
        assert len(report.summary) > 0
    
    def test_screener_with_valuation(self):
        """测试带估值数据的分析"""
        df = generate_test_price_data(num_days=300)
        screener = SectorRotationScreener()
        
        valuation_data = {
            "XLK": {"pe": 30, "pe_percentile": 0.85},
            "XLF": {"pe": 10, "pe_percentile": 0.15}
        }
        
        report = screener.analyze(df, valuation_data=valuation_data)
        
        assert isinstance(report, SectorRotationReport)
    
    def test_get_top_sectors(self):
        """测试获取Top板块"""
        df = generate_test_price_data(num_days=300)
        screener = SectorRotationScreener()
        
        top_sectors = screener.get_top_sectors(df, top_n=3)
        
        assert len(top_sectors) == 3
        assert all(s in screener.sector_etfs for s in top_sectors)
    
    def test_get_rotation_candidates(self):
        """测试获取轮动候选"""
        df = generate_test_price_data(num_days=300)
        screener = SectorRotationScreener()
        
        candidates = screener.get_rotation_candidates(df)
        
        assert "exit_candidates" in candidates
        assert "enter_candidates" in candidates
        assert "internal_rotation" in candidates
        assert "timestamp" in candidates


class TestSectorRankings:
    """板块排名测试"""
    
    def test_rankings_order(self):
        """测试排名顺序"""
        df = generate_test_price_data(num_days=300)
        screener = SectorRotationScreener()
        report = screener.analyze(df)
        
        rankings = report.sector_rankings
        
        assert len(rankings) > 0
        assert rankings[0]["rank"] == 1
        
        for i in range(len(rankings) - 1):
            assert rankings[i]["rank"] < rankings[i+1]["rank"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
