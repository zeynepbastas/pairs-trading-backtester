# Statistical Arbitrage / Pairs Trading Backtester

A pairs trading research pipeline: universe screening → cointegration testing →
mean-reversion signal generation → vectorized backtest with transaction costs →
walk-forward validation.

## How it works

1. **Data** (`src/data.py`): downloads daily adjusted close prices with yfinance for a
   sector universe (`banks`, `airlines`, `energy`, `retail`) and caches them in `data/`.
2. **Pair screening** (`src/cointegration.py`): tests every pair in the universe with
   Engle-Granger, keeps pairs with a finite, short enough half-life, and confirms them
   with a Johansen trace test.
3. **Signals** (`src/signals.py`): computes a rolling z-score of the spread. Enters when
   |z| crosses the entry threshold, exits when it reverts toward the mean, and stops out
   when |z| gets large enough to suggest the relationship has broken.
4. **Backtest** (`src/backtest.py`): vectorized engine with a fixed cost per trade in
   basis points plus a slippage term that scales with trade size.
5. **Validation** (`src/metrics.py`, `src/pipeline.py`): rolling walk-forward windows.
   Pairs are selected on each training window only and traded on the following test
   window, so results are out of sample and avoid look-ahead bias in pair selection.
   Reports Sharpe ratio, annualized return, max drawdown, turnover, win rate and
   number of trades.

## Project structure

```
├── src/
│   ├── data.py            # price data download and caching (yfinance)
│   ├── cointegration.py   # Engle-Granger + Johansen pair screening
│   ├── signals.py         # z-score mean-reversion signal
│   ├── backtest.py        # vectorized backtest engine (costs, slippage)
│   ├── metrics.py         # performance metrics, walk-forward splits
│   └── pipeline.py        # runs the full pipeline end to end
├── dashboard/
│   └── app.py             # Streamlit dashboard
├── requirements.txt
└── README.md
```

`data/` and `outputs/` are created on the first run and are gitignored.

## Quickstart

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Run the full pipeline (defaults: --sector banks --start 2019-01-01 --end 2026-07-01)
python -m src.pipeline --sector banks --start 2019-01-01 --end 2026-07-01

# Launch the dashboard
streamlit run dashboard/app.py
```

### Pipeline options

| Flag | Default | Description |
|---|---|---|
| `--sector` | `banks` | One of `banks`, `airlines`, `energy`, `retail` |
| `--start`, `--end` | `2019-01-01`, `2026-07-01` | Date range for price data |
| `--train-days` | `252` | Length of each walk-forward training window (trading days) |
| `--test-days` | `63` | Length of each walk-forward test window (trading days) |
| `--exclude-pair A/B` | none | Remove a pair from the candidate universe (repeatable) |

The equity curve and a per-window log are written to `outputs/` as CSV files.
