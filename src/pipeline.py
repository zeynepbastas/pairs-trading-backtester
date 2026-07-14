"""
End-to-end pipeline: fetch data -> screen pairs -> walk-forward backtest -> report.

Usage:
    python -m src.pipeline --sector banks --start 2019-01-01 --end 2026-07-01
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.data import get_sector_prices
from src.cointegration import screen_pairs
from src.signals import SignalParams, build_spread, generate_positions
from src.backtest import CostModel, run_backtest
from src.metrics import summarize, walk_forward_splits

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


def _run_id(sector: str, exclude_pair_args: list[str]) -> str:
    """
    Build a unique, descriptive filename stem so repeated runs never overwrite
    each other's outputs: sector, an excl_A-B suffix per excluded pair (if
    any), and a timestamp.
    """
    parts = [sector]
    for pair in exclude_pair_args:
        parts.append("excl_" + pair.replace("/", "-"))
    parts.append(datetime.now().strftime("%Y%m%d_%H%M%S"))
    return "_".join(parts)


def walk_forward_backtest(
    prices: pd.DataFrame,
    train_days: int = 252,
    test_days: int = 63,
    signal_params: SignalParams = SignalParams(),
    cost_model: CostModel = CostModel(),
    exclude_pairs: frozenset[frozenset[str]] = frozenset(),
) -> pd.DataFrame:
    """
    For each walk-forward window: screen pairs on the TRAIN window only, then
    trade the top pair out-of-sample on the TEST window. Stitches together the
    out-of-sample equity curve across all windows -- this is the number that
    matters, not the in-sample backtest.
    """
    splits = walk_forward_splits(prices.index, train_days, test_days)
    oos_returns = []
    window_log = []

    for train_idx, test_idx in splits:
        train_prices = prices.loc[train_idx]
        pairs = screen_pairs(train_prices, require_johansen=True, exclude_pairs=exclude_pairs)

        if not pairs:
            continue

        best = pairs[0]  # lowest EG p-value on the training window
        full_window_prices = prices.loc[train_idx.union(test_idx)]
        spread = build_spread(full_window_prices, best.asset_a, best.asset_b, best.hedge_ratio)
        positions = generate_positions(spread, signal_params)

        test_positions = positions.loc[test_idx]
        result = run_backtest(
            prices, best.asset_a, best.asset_b, best.hedge_ratio, test_positions, cost_model
        )
        oos_returns.append(result.daily_returns)
        window_log.append(
            {
                "train_start": str(train_idx[0].date()),
                "test_start": str(test_idx[0].date()),
                "test_end": str(test_idx[-1].date()),
                "pair": f"{best.asset_a}/{best.asset_b}",
                "eg_pvalue": round(best.eg_pvalue, 4),
                "half_life_days": round(best.half_life, 1),
            }
        )

    stitched = pd.concat(oos_returns).sort_index() if oos_returns else pd.Series(dtype=float)
    log_df = pd.DataFrame(window_log)
    return stitched, log_df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sector", default="banks")
    parser.add_argument("--start", default="2019-01-01")
    parser.add_argument("--end", default="2026-07-01")
    parser.add_argument("--train-days", type=int, default=252)
    parser.add_argument("--test-days", type=int, default=63)
    parser.add_argument(
        "--exclude-pair",
        action="append",
        default=[],
        metavar="A/B",
        help="Exclude an asset pair from the candidate universe (e.g. --exclude-pair PNC/TFC). Repeatable.",
    )
    args = parser.parse_args()

    exclude_pairs = frozenset(frozenset(p.split("/")) for p in args.exclude_pair)

    print(f"Fetching {args.sector} price data...")
    prices = get_sector_prices(args.sector, args.start, args.end)

    print("Running walk-forward backtest (out-of-sample only)...")
    oos_returns, window_log = walk_forward_backtest(
        prices, train_days=args.train_days, test_days=args.test_days, exclude_pairs=exclude_pairs
    )

    if oos_returns.empty:
        print("No valid pairs found across any walk-forward window. Try a different sector or wider date range.")
        return

    equity_curve = 1_000_000 * (1 + oos_returns).cumprod()

    class _Result:
        pass

    result = _Result()
    result.daily_returns = oos_returns
    result.equity_curve = equity_curve
    result.positions = pd.Series(0, index=oos_returns.index)  # placeholder, trades logged separately
    result.turnover = pd.Series(0, index=oos_returns.index)

    from src.metrics import sharpe_ratio, max_drawdown, annualized_return

    print("\n--- Out-of-sample results ---")
    print(f"Sharpe:        {sharpe_ratio(oos_returns):.2f}")
    print(f"Ann. return:   {annualized_return(oos_returns):.1%}")
    print(f"Max drawdown:  {max_drawdown(equity_curve):.1%}")
    print(f"Windows traded: {len(window_log)}")

    run_id = _run_id(args.sector, args.exclude_pair)
    equity_path = OUTPUT_DIR / f"{run_id}_equity_curve.csv"
    window_log_path = OUTPUT_DIR / f"{run_id}_window_log.csv"
    equity_curve.to_frame("equity").to_csv(equity_path)
    window_log.to_csv(window_log_path, index=False)
    print(f"\nSaved results to {equity_path} and {window_log_path}")


if __name__ == "__main__":
    main()
