"""
Mean-reversion signal generation on the cointegrated spread.

Signal logic:
  spread_t   = log(price_A) - hedge_ratio * log(price_B)
  z_t        = (spread_t - rolling_mean) / rolling_std
  long spread  when z_t < -entry_z   (spread cheap -> long A, short B)
  short spread when z_t > +entry_z   (spread rich  -> short A, long B)
  exit         when |z_t| < exit_z   (reverted to mean)
  stop out     when |z_t| > stop_z   (cointegration relationship may have broken)
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SignalParams:
    lookback: int = 30
    entry_z: float = 2.0
    exit_z: float = 0.5
    stop_z: float = 4.0


def build_spread(prices: pd.DataFrame, asset_a: str, asset_b: str, hedge_ratio: float) -> pd.Series:
    log_a = np.log(prices[asset_a])
    log_b = np.log(prices[asset_b])
    return log_a - hedge_ratio * log_b


def zscore(spread: pd.Series, lookback: int) -> pd.Series:
    rolling_mean = spread.rolling(lookback).mean()
    rolling_std = spread.rolling(lookback).std()
    return (spread - rolling_mean) / rolling_std


def generate_positions(spread: pd.Series, params: SignalParams) -> pd.Series:
    """
    Returns a position series in {-1, 0, +1} representing the spread position
    (long spread = +1 = long A / short B; short spread = -1 = short A / long B).
    State machine, not a pure vectorized threshold crossing, because entries and
    exits use different thresholds (hysteresis) to avoid whipsaw at the boundary.
    """
    z = zscore(spread, params.lookback)
    position = np.zeros(len(z))
    state = 0

    z_values = z.to_numpy()
    for i in range(len(z_values)):
        zt = z_values[i]
        if np.isnan(zt):
            position[i] = state
            continue

        if state == 0:
            if zt <= -params.entry_z:
                state = 1
            elif zt >= params.entry_z:
                state = -1
        elif state == 1:
            if zt >= -params.exit_z or zt <= -params.stop_z:
                state = 0
        elif state == -1:
            if zt <= params.exit_z or zt >= params.stop_z:
                state = 0

        position[i] = state

    return pd.Series(position, index=z.index, name="position")
