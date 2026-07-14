"""
Price data ingestion.

Pulls daily adjusted close prices for a sector universe via yfinance and caches
them locally as parquet so repeated pipeline runs don't hammer the API.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# Starter universes. Extend freely -- sector-mate pairs tend to cointegrate
# because they share systematic risk factors (regulation, input costs, demand).
SECTOR_UNIVERSES = {
    "banks": ["JPM", "BAC", "WFC", "C", "GS", "MS", "USB", "PNC", "TFC", "COF"],
    "airlines": ["DAL", "UAL", "AAL", "LUV", "ALK", "JBLU"],
    "energy": ["XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PSX", "VLO"],
    "retail": ["WMT", "TGT", "COST", "KR", "DG", "DLTR"],
}


def fetch_prices(tickers: list[str], start: str, end: str, use_cache: bool = True) -> pd.DataFrame:
    """Fetch adjusted close prices for a list of tickers, return wide DataFrame."""
    cache_key = f"{'-'.join(sorted(tickers))}_{start}_{end}.csv"
    cache_path = DATA_DIR / cache_key

    if use_cache and cache_path.exists():
        return pd.read_csv(cache_path, index_col=0, parse_dates=True)

    raw = yf.download(tickers, start=start, end=end, auto_adjust=True, progress=False)
    if raw.empty:
        raise RuntimeError(
            f"No data returned for {tickers}. Check ticker validity and network access."
        )

    prices = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    prices = prices.dropna(axis=1, how="all")
    prices = prices.ffill().dropna()

    dropped = set(tickers) - set(prices.columns)
    if dropped:
        print(f"Warning: dropped tickers with no usable data: {sorted(dropped)}")

    prices.to_csv(cache_path)
    return prices


def get_sector_prices(sector: str, start: str, end: str) -> pd.DataFrame:
    if sector not in SECTOR_UNIVERSES:
        raise ValueError(f"Unknown sector '{sector}'. Options: {list(SECTOR_UNIVERSES)}")
    return fetch_prices(SECTOR_UNIVERSES[sector], start, end)
