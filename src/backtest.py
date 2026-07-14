"""
Vectorized pairs-trading backtest.

Models a dollar-neutral spread position: for position = +1 (long spread), we are
long $1 of asset A and short $hedge_ratio of asset B (rescaled to be dollar
neutral). Costs are modeled explicitly -- this is the part naive backtests skip
and the part interviewers ask about first.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class CostModel:
    fixed_bps: float = 2.0          # fixed cost per trade, in basis points of notional
    slippage_bps_per_unit: float = 5.0  # extra bps of slippage scaled by trade size vs avg volume proxy


@dataclass
class BacktestResult:
    equity_curve: pd.Series
    daily_returns: pd.Series
    positions: pd.Series
    turnover: pd.Series
    gross_pnl: pd.Series
    costs: pd.Series


def run_backtest(
    prices: pd.DataFrame,
    asset_a: str,
    asset_b: str,
    hedge_ratio: float,
    positions: pd.Series,
    cost_model: CostModel = CostModel(),
    capital: float = 1_000_000.0,
) -> BacktestResult:
    price_a = prices[asset_a].reindex(positions.index)
    price_b = prices[asset_b].reindex(positions.index)

    ret_a = price_a.pct_change().fillna(0)
    ret_b = price_b.pct_change().fillna(0)

    # Dollar-neutral leg weights: $1 long A, $hedge_ratio short B, normalized
    weight_a = 1.0
    weight_b = -hedge_ratio
    gross_leverage = abs(weight_a) + abs(weight_b)
    weight_a, weight_b = weight_a / gross_leverage, weight_b / gross_leverage

    spread_return = weight_a * ret_a + weight_b * ret_b
    gross_pnl = positions.shift(1).fillna(0) * spread_return

    # Turnover: absolute change in position, triggers a trade on both legs
    turnover = positions.diff().abs().fillna(0)

    # Cost = fixed bps + slippage bps scaled by trade size, applied only when trading
    trade_cost_bps = cost_model.fixed_bps + cost_model.slippage_bps_per_unit * turnover
    costs = turnover * (trade_cost_bps / 10_000)

    net_returns = gross_pnl - costs
    equity_curve = capital * (1 + net_returns).cumprod()

    return BacktestResult(
        equity_curve=equity_curve,
        daily_returns=net_returns,
        positions=positions,
        turnover=turnover,
        gross_pnl=gross_pnl,
        costs=costs,
    )
