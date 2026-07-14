"""
Performance metrics and walk-forward validation.

Walk-forward validation matters here because cointegration screening on the
FULL sample and then backtesting on that SAME sample is look-ahead bias: you
selected pairs because they were mean-reverting over the exact window you're
now testing them on. Walk-forward re-screens pairs on a rolling in-sample
window and only trades them on the following out-of-sample window.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def sharpe_ratio(daily_returns: pd.Series, risk_free: float = 0.0) -> float:
    excess = daily_returns - risk_free / TRADING_DAYS
    if excess.std() == 0:
        return 0.0
    return np.sqrt(TRADING_DAYS) * excess.mean() / excess.std()


def max_drawdown(equity_curve: pd.Series) -> float:
    running_max = equity_curve.cummax()
    drawdown = equity_curve / running_max - 1
    return drawdown.min()


def annualized_return(daily_returns: pd.Series) -> float:
    total_return = (1 + daily_returns).prod()
    n_years = len(daily_returns) / TRADING_DAYS
    return total_return ** (1 / n_years) - 1 if n_years > 0 else np.nan


def annualized_turnover(turnover: pd.Series) -> float:
    return turnover.sum() / (len(turnover) / TRADING_DAYS)


@dataclass
class PerformanceSummary:
    sharpe: float
    annual_return: float
    max_drawdown: float
    annual_turnover: float
    win_rate: float
    n_trades: int

    def __str__(self) -> str:
        return (
            f"Sharpe: {self.sharpe:.2f} | "
            f"Ann. Return: {self.annual_return:.1%} | "
            f"Max DD: {self.max_drawdown:.1%} | "
            f"Ann. Turnover: {self.annual_turnover:.1f}x | "
            f"Win Rate: {self.win_rate:.1%} | "
            f"Trades: {self.n_trades}"
        )


def summarize(backtest_result) -> PerformanceSummary:
    daily = backtest_result.daily_returns
    trades = (backtest_result.positions.diff().fillna(0) != 0).sum()
    winning_days = (daily[daily != 0] > 0).mean() if (daily != 0).any() else 0.0

    return PerformanceSummary(
        sharpe=sharpe_ratio(daily),
        annual_return=annualized_return(daily),
        max_drawdown=max_drawdown(backtest_result.equity_curve),
        annual_turnover=annualized_turnover(backtest_result.turnover),
        win_rate=winning_days,
        n_trades=int(trades),
    )


def walk_forward_splits(
    index: pd.DatetimeIndex, train_days: int = 252, test_days: int = 63
) -> list[tuple[pd.DatetimeIndex, pd.DatetimeIndex]]:
    """
    Rolling walk-forward windows: e.g. train on 1 trading year, test on the
    following quarter, then roll forward by one quarter and repeat.
    """
    splits = []
    start = 0
    while start + train_days + test_days <= len(index):
        train_idx = index[start : start + train_days]
        test_idx = index[start + train_days : start + train_days + test_days]
        splits.append((train_idx, test_idx))
        start += test_days
    return splits
