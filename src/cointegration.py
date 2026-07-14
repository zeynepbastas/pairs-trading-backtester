"""
Pair screening via Engle-Granger cointegration, with Johansen as a confirmation
step on the shortlist.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import coint, adfuller
from statsmodels.tsa.vector_ar.vecm import coint_johansen


@dataclass
class PairResult:
    asset_a: str
    asset_b: str
    eg_pvalue: float
    hedge_ratio: float          # beta from regressing A on B
    half_life: float            # mean-reversion speed of the spread, in days
    johansen_confirmed: bool


def _engle_granger(y: pd.Series, x: pd.Series) -> tuple[float, float]:
    """Regress y on x, return (hedge_ratio, EG cointegration p-value)."""
    x_const = sm.add_constant(x)
    model = sm.OLS(y, x_const).fit()
    hedge_ratio = model.params.iloc[1]
    _, pvalue, _ = coint(y, x)
    return hedge_ratio, pvalue


def _spread_half_life(spread: pd.Series) -> float:
    """
    Estimate mean-reversion half-life via an AR(1) fit on the spread:
        delta_spread_t = alpha * spread_{t-1} + eps
    Half-life = -ln(2) / alpha. A negative alpha implies mean reversion.
    """
    spread_lag = spread.shift(1).dropna()
    spread_diff = spread.diff().dropna()
    spread_lag = spread_lag.loc[spread_diff.index]

    x = sm.add_constant(spread_lag)
    model = sm.OLS(spread_diff, x).fit()
    alpha = model.params.iloc[1]

    if alpha >= 0:
        return np.inf  # not mean-reverting
    return -np.log(2) / alpha


def _johansen_confirms(y: pd.Series, x: pd.Series, significance: str = "95%") -> bool:
    """Run Johansen trace test on the pair; confirm at least one cointegrating vector."""
    df = pd.concat([y, x], axis=1).dropna()
    # Highly correlated series (e.g. same-sector equities) push statsmodels'
    # non-symmetric eigensolver to occasionally return eigenvalues with a
    # negligible (~1e-15) imaginary component that it then discards -- a
    # known, harmless numerical artifact, not a sign of a bad fit.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=np.exceptions.ComplexWarning)
        result = coint_johansen(df, det_order=0, k_ar_diff=1)
    trace_stat = result.lr1[0]
    crit_col = {"90%": 0, "95%": 1, "99%": 2}[significance]
    crit_value = result.cvt[0, crit_col]
    return trace_stat > crit_value


def screen_pairs(
    prices: pd.DataFrame,
    pvalue_threshold: float = 0.05,
    max_half_life: float = 60.0,
    require_johansen: bool = True,
    exclude_pairs: frozenset[frozenset[str]] = frozenset(),
) -> list[PairResult]:
    """
    Screen all pairs in `prices` for cointegration. Returns pairs that pass:
      1. Engle-Granger p-value < pvalue_threshold
      2. Estimated half-life is finite and under max_half_life days
         (a "cointegrated" pair with a 400-day half-life is useless for trading)
      3. Optionally, Johansen trace test confirmation

    `exclude_pairs` removes specific asset pairs from the candidate universe
    entirely (e.g. to test whether a strategy's edge depends on one dominant,
    repeatedly-selected pair).
    """
    log_prices = np.log(prices)
    results = []

    for a, b in combinations(log_prices.columns, 2):
        if frozenset((a, b)) in exclude_pairs:
            continue
        y, x = log_prices[a], log_prices[b]

        hedge_ratio, eg_p = _engle_granger(y, x)
        if eg_p >= pvalue_threshold:
            continue

        spread = y - hedge_ratio * x
        half_life = _spread_half_life(spread)
        if not np.isfinite(half_life) or half_life > max_half_life or half_life < 1:
            continue

        johansen_ok = _johansen_confirms(y, x) if require_johansen else True
        if require_johansen and not johansen_ok:
            continue

        results.append(PairResult(a, b, eg_p, hedge_ratio, half_life, johansen_ok))

    return sorted(results, key=lambda r: r.eg_pvalue)
