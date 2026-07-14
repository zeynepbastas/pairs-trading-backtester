# Statistical Arbitrage / Pairs Trading Backtester

A from-scratch pairs trading research pipeline: universe screening → cointegration
testing → mean-reversion signal generation → vectorized backtest with realistic
transaction costs → walk-forward validation → research writeup.

This is built to be a portfolio piece for quant research / quant trading recruiting,
not a toy. Every stage is written to be defensible in an interview: you should be
able to explain *why* each design choice was made, not just that it "works."

## Project structure

```
pairs_trading/
├── src/
│   ├── data.py            # price data ingestion (yfinance)
│   ├── cointegration.py   # Engle-Granger + Johansen pair screening
│   ├── signals.py         # z-score mean-reversion signal
│   ├── backtest.py        # vectorized backtest engine (costs, slippage, sizing)
│   ├── metrics.py         # Sharpe, max drawdown, turnover, walk-forward split
│   └── pipeline.py        # orchestrates the full run end-to-end
├── dashboard/
│   └── app.py              # Streamlit dashboard for live results
├── notebooks/
│   └── research_note.md    # template for your write-up (fill in after each run)
├── data/                    # cached price data (gitignored)
├── outputs/                 # backtest results, plots (gitignored)
├── requirements.txt
└── README.md
```

## Quickstart

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Run the full pipeline on a default sector universe (US banks)
python -m src.pipeline --sector banks --start 2019-01-01 --end 2026-07-01

# Launch the dashboard
streamlit run dashboard/app.py
```

## Design decisions worth knowing cold for interviews

1. **Engle-Granger vs Johansen**: Engle-Granger is used for pairwise screening
   (fast, simple, directionally interpretable). Johansen is run as a confirmation
   step on the shortlisted pairs since it handles the case where the EG regression
   direction (Y on X vs X on Y) matters and can give inconsistent results.
2. **Backtest is vectorized, not event-driven**, because at daily/hourly frequency
   with a linear signal, vectorization is both faster and easier to audit — you can
   trace exactly what happened at every bar. An event-driven engine only earns its
   complexity at tick-level / intraday microstructure work (see the LOB project).
3. **Costs are modeled explicitly**: fixed bps per trade + a slippage penalty
   proportional to trade size relative to a rolling average volume proxy. A backtest
   with zero transaction costs is the single most common reason a stat arb project
   gets picked apart in interviews — don't skip this.
4. **Walk-forward validation**: pairs are re-screened on a rolling basis rather than
   selected once on the full sample and backtested in-sample. This avoids the
   textbook mistake of cointegration look-ahead bias (finding pairs that were
   cointegrated *over the whole period you're testing on*).

## Deploying (GitHub Student Pack)

- **DigitalOcean**: spin up a small droplet, `pip install -r requirements.txt`,
  run the Streamlit dashboard behind `nginx` or just `streamlit run --server.port 80`.
  Your $200 credit covers this easily for the life of the project.
- **Domain**: point your free Namecheap/Name.com domain at the droplet's IP via an
  A record so the dashboard lives at a real URL you can put on your resume.
- **GitHub Actions**: add a scheduled workflow (`.github/workflows/refresh.yml`) that
  re-runs the pipeline nightly and commits updated results — this gives you a repo
  with a live commit history and green CI badge, which reads well to recruiters
  skimming GitHub profiles.
