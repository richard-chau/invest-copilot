import polars as pl
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import numpy as np

from .sector_screener import SectorRotationScreener, SectorRotationReport

SECTOR_ETFS = ["XLK", "XLF", "XLY", "XLE", "XLV", "XLI", "XLB", "XLU", "XLP", "XLRE", "XLC"]


class SectorRotationBacktest:
    """
    板块轮动策略回测
    
    测试信号的有效性:
    1. 预测性信号的命中率
    2. 确认性信号的未来收益
    3. 整体策略的Sharpe和最大回撤
    """
    
    def __init__(
        self,
        price_df: pl.DataFrame,
        sector_etfs: List[str] = None,
        benchmark: str = "SPY",
        initial_capital: float = 100000
    ):
        self.price_df = price_df
        self.sector_etfs = sector_etfs or SECTOR_ETFS
        self.benchmark = benchmark
        self.initial_capital = initial_capital
        self.screener = SectorRotationScreener(sector_etfs, benchmark)
    
    def run_backtest(
        self,
        holding_period: int = 20,
        top_n: int = 3,
        rebalance_freq: int = 20,
        strategy: str = "momentum"
    ) -> Dict:
        """
        运行回测
        
        Args:
            holding_period: 持仓周期(天)
            top_n: 持有Top N板块
            rebalance_freq: 再平衡频率(天)
            strategy: 策略类型 "momentum" | "signal" | "hybrid"
            
        Returns:
            回测结果
        """
        df = self.price_df.clone().sort("timestamp")
        unique_dates = df["timestamp"].unique().sort()
        
        if len(unique_dates) < 100:
            return {"error": "Insufficient data for backtest"}
        
        positions = {}
        cash = self.initial_capital
        trades = []
        
        signals_history = []
        
        rebalance_dates = unique_dates[::rebalance_freq].to_list()
        
        for i, date in enumerate(rebalance_dates):
            date_idx = unique_dates.to_list().index(date)
            lookback_start = max(0, date_idx - 252)
            
            hist_df = df.filter(
                (pl.col("timestamp") >= unique_dates[lookback_start]) &
                (pl.col("timestamp") <= date)
            )
            
            available_symbols = hist_df.filter(
                pl.col("symbol").is_in(self.sector_etfs + [self.benchmark])
            )["symbol"].unique().to_list()
            
            if len([s for s in self.sector_etfs if s in available_symbols]) < len(self.sector_etfs) * 0.8:
                continue
            
            try:
                report = self.screener.analyze(hist_df, include_internal=False)
                
                target_sectors = []
                
                if strategy == "momentum":
                    target_sectors = [r["symbol"] for r in report.sector_rankings[:top_n]]
                
                elif strategy == "signal":
                    enter_sectors = set([s["sector"] for s in report.enter_candidates])
                    target_sectors = [r["symbol"] for r in report.sector_rankings 
                                     if r["symbol"] in enter_sectors][:top_n]
                
                elif strategy == "hybrid":
                    top_momentum = [r["symbol"] for r in report.sector_rankings[:top_n * 2]]
                    enter_sectors = set([s["sector"] for s in report.enter_candidates])
                    exit_sectors = set([s["sector"] for s in report.exit_candidates])
                    
                    target_sectors = [s for s in top_momentum if s not in exit_sectors][:top_n]
                    
                    for s in enter_sectors:
                        if s in top_momentum and s not in target_sectors and len(target_sectors) < top_n:
                            target_sectors.append(s)
                
                for sector in list(positions.keys()):
                    if sector not in target_sectors:
                        price = self._get_price(df, sector, date)
                        if price and price > 0:
                            cash += positions[sector] * price
                            trades.append({
                                "date": date,
                                "sector": sector,
                                "action": "sell",
                                "price": price,
                                "shares": positions[sector]
                            })
                        del positions[sector]
                
                if target_sectors:
                    per_position = cash / max(len(target_sectors) - len(positions), 1)
                    
                    for sector in target_sectors:
                        if sector not in positions:
                            price = self._get_price(df, sector, date)
                            if price and price > 0:
                                shares = int(per_position / price)
                                if shares > 0 and shares * price <= cash:
                                    positions[sector] = shares
                                    cash -= shares * price
                                    trades.append({
                                        "date": date,
                                        "sector": sector,
                                        "action": "buy",
                                        "price": price,
                                        "shares": shares
                                    })
                
                signals_history.append({
                    "date": date,
                    "target_sectors": target_sectors,
                    "predictive_count": len(report.predictive_signals),
                    "confirmatory_count": len(report.confirmatory_signals)
                })
                
            except Exception as e:
                continue
        
        portfolio_values = self._calculate_portfolio_series(df, positions, cash, unique_dates)
        
        results = self._calculate_metrics(portfolio_values, df)
        results["trades"] = trades
        results["signals_history"] = signals_history
        results["final_positions"] = positions
        results["final_cash"] = cash
        
        return results
    
    def _calculate_portfolio_series(
        self,
        df: pl.DataFrame,
        positions: Dict,
        cash: float,
        unique_dates
    ) -> List[Dict]:
        """计算每日组合价值序列"""
        portfolio_values = []
        
        for date in unique_dates:
            portfolio_value = cash
            
            for sector, shares in positions.items():
                price = self._get_price(df, sector, date)
                if price and price > 0:
                    portfolio_value += shares * price
            
            portfolio_values.append({
                "date": date,
                "value": portfolio_value
            })
        
        return portfolio_values
    
    def _get_price(self, df: pl.DataFrame, symbol: str, date: datetime) -> Optional[float]:
        """获取指定日期的价格"""
        result = df.filter(
            (pl.col("symbol") == symbol) &
            (pl.col("timestamp") == date)
        ).select("close")
        
        if len(result) > 0:
            return result.item()
        
        result = df.filter(
            (pl.col("symbol") == symbol) &
            (pl.col("timestamp") <= date)
        ).sort("timestamp", descending=True).select("close")
        
        if len(result) > 0:
            return result.item()
        return None
    
    def _calculate_metrics(
        self,
        portfolio_values: List[Dict],
        df: pl.DataFrame
    ) -> Dict:
        """计算回测指标"""
        if len(portfolio_values) < 2:
            return {
                "total_return": 0,
                "sharpe": 0,
                "max_drawdown": 0
            }
        
        values_df = pl.DataFrame(portfolio_values).sort("date")
        values = values_df["value"].to_list()
        
        total_return = (values[-1] - values[0]) / values[0] if values[0] > 0 else 0
        
        daily_returns = []
        for i in range(1, len(values)):
            if values[i-1] > 0:
                daily_returns.append((values[i] - values[i-1]) / values[i-1])
        
        if daily_returns:
            mean_return = np.mean(daily_returns)
            std_return = np.std(daily_returns)
            sharpe = (mean_return * 252) / (std_return * np.sqrt(252)) if std_return > 0 else 0
        else:
            sharpe = 0
        
        peak = values[0]
        max_drawdown = 0
        for v in values:
            if v > peak:
                peak = v
            drawdown = (v - peak) / peak if peak > 0 else 0
            if drawdown < max_drawdown:
                max_drawdown = drawdown
        
        benchmark_values = df.filter(
            pl.col("symbol") == self.benchmark
        ).select(["timestamp", "close"]).sort("timestamp")
        
        benchmark_return = 0
        if len(benchmark_values) >= 2:
            bench_closes = benchmark_values["close"].to_list()
            benchmark_return = (bench_closes[-1] - bench_closes[0]) / bench_closes[0]
        
        return {
            "total_return": total_return,
            "annual_return": (1 + total_return) ** (252 / len(values)) - 1 if len(values) > 0 and total_return > -1 else 0,
            "sharpe": sharpe,
            "max_drawdown": max_drawdown,
            "benchmark_return": benchmark_return,
            "excess_return": total_return - benchmark_return,
            "final_value": values[-1] if values else self.initial_capital,
            "num_trades": len(portfolio_values)
        }
    
    def test_signal_accuracy(
        self,
        forward_days: int = 20
    ) -> Dict:
        """
        测试信号的准确性
        
        检验预测性信号和确认性信号发出后N天的收益
        """
        df = self.price_df.clone().sort("timestamp")
        unique_dates = df["timestamp"].unique().sort()
        
        predictive_hits = {"bullish": [], "bearish": []}
        confirmatory_hits = {"bullish": [], "bearish": []}
        
        test_dates = unique_dates[50:-forward_days].to_list()
        
        for i, date in enumerate(test_dates):
            actual_idx = unique_dates.to_list().index(date)
            future_idx = actual_idx + forward_days
            
            if future_idx >= len(unique_dates):
                continue
                
            future_date = unique_dates[future_idx]
            
            lookback_df = df.filter(pl.col("timestamp") <= date)
            
            try:
                report = self.screener.analyze(lookback_df, include_internal=False)
                
                for sig in report.predictive_signals:
                    sector = sig["sector"]
                    current_price = self._get_price(df, sector, date)
                    future_price = self._get_price(df, sector, future_date)
                    
                    if current_price and future_price and current_price > 0:
                        forward_return = (future_price - current_price) / current_price
                        predictive_hits[sig["direction"]].append({
                            "sector": sector,
                            "signal_type": sig["signal_type"],
                            "forward_return": forward_return,
                            "date": date
                        })
                
                for sig in report.confirmatory_signals:
                    sector = sig["sector"]
                    current_price = self._get_price(df, sector, date)
                    future_price = self._get_price(df, sector, future_date)
                    
                    if current_price and future_price and current_price > 0:
                        forward_return = (future_price - current_price) / current_price
                        confirmatory_hits[sig["direction"]].append({
                            "sector": sector,
                            "signal_type": sig["signal_type"],
                            "forward_return": forward_return,
                            "confirmed": sig.get("confirmed", False),
                            "date": date
                        })
                        
            except Exception:
                continue
        
        results = {}
        
        for direction in ["bullish", "bearish"]:
            signals = predictive_hits[direction]
            if signals:
                avg_return = np.mean([s["forward_return"] for s in signals])
                win_rate = len([s for s in signals if (s["forward_return"] > 0 if direction == "bullish" else s["forward_return"] < 0)]) / len(signals)
                results[f"predictive_{direction}"] = {
                    "count": len(signals),
                    "avg_return": avg_return,
                    "win_rate": win_rate
                }
        
        for direction in ["bullish", "bearish"]:
            signals = confirmatory_hits[direction]
            if signals:
                avg_return = np.mean([s["forward_return"] for s in signals])
                win_rate = len([s for s in signals if (s["forward_return"] > 0 if direction == "bullish" else s["forward_return"] < 0)]) / len(signals)
                results[f"confirmatory_{direction}"] = {
                    "count": len(signals),
                    "avg_return": avg_return,
                    "win_rate": win_rate
                }
        
        return results
