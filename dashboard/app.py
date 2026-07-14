"""
Streamlit dashboard for the pairs trading backtester.

Run with: streamlit run dashboard/app.py
Deploy on a DigitalOcean droplet (GitHub Student Pack credit) and point your
free domain at it for a live link on your resume.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data import SECTOR_UNIVERSES, get_sector_prices
from src.cointegration import screen_pairs
from src.signals import SignalParams, build_spread, generate_positions, zscore
from src.backtest import CostModel, run_backtest
from src.metrics import summarize

st.set_page_config(page_title="Pairs Trading Research", layout="wide")
st.title("Statistical Arbitrage — Pairs Trading Dashboard")

with st.sidebar:
    st.header("Configuration")
    sector = st.selectbox("Sector universe", list(SECTOR_UNIVERSES.keys()))
    start = st.date_input("Start date", pd.Timestamp("2021-01-01"))
    end = st.date_input("End date", pd.Timestamp.today())
    lookback = st.slider("Z-score lookback (days)", 10, 90, 30)
    entry_z = st.slider("Entry z-score", 1.0, 3.5, 2.0, 0.25)
    exit_z = st.slider("Exit z-score", 0.0, 1.5, 0.5, 0.25)
    run_button = st.button("Run screen + backtest")

if run_button:
    with st.spinner("Fetching prices and screening pairs..."):
        prices = get_sector_prices(sector, str(start), str(end))
        pairs = screen_pairs(prices)

    if not pairs:
        st.warning("No cointegrated pairs found for this universe/date range. Try widening the date range.")
    else:
        st.subheader(f"Found {len(pairs)} cointegrated pair(s)")
        pair_table = pd.DataFrame(
            [
                {
                    "Pair": f"{p.asset_a}/{p.asset_b}",
                    "EG p-value": round(p.eg_pvalue, 4),
                    "Hedge ratio": round(p.hedge_ratio, 3),
                    "Half-life (days)": round(p.half_life, 1),
                    "Johansen confirmed": p.johansen_confirmed,
                }
                for p in pairs
            ]
        )
        st.dataframe(pair_table, use_container_width=True)

        best = pairs[0]
        st.subheader(f"Best pair: {best.asset_a} / {best.asset_b}")

        params = SignalParams(lookback=lookback, entry_z=entry_z, exit_z=exit_z)
        spread = build_spread(prices, best.asset_a, best.asset_b, best.hedge_ratio)
        z = zscore(spread, lookback)
        positions = generate_positions(spread, params)
        result = run_backtest(prices, best.asset_a, best.asset_b, best.hedge_ratio, positions, CostModel())
        summary = summarize(result)

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Sharpe", f"{summary.sharpe:.2f}")
        col2.metric("Annual Return", f"{summary.annual_return:.1%}")
        col3.metric("Max Drawdown", f"{summary.max_drawdown:.1%}")
        col4.metric("Trades", summary.n_trades)

        fig_equity = go.Figure()
        fig_equity.add_trace(go.Scatter(x=result.equity_curve.index, y=result.equity_curve, name="Equity"))
        fig_equity.update_layout(title="Equity Curve (net of costs)", height=350)
        st.plotly_chart(fig_equity, use_container_width=True)

        fig_z = go.Figure()
        fig_z.add_trace(go.Scatter(x=z.index, y=z, name="z-score"))
        fig_z.add_hline(y=entry_z, line_dash="dash", line_color="red")
        fig_z.add_hline(y=-entry_z, line_dash="dash", line_color="red")
        fig_z.add_hline(y=0, line_dash="dot", line_color="gray")
        fig_z.update_layout(title="Spread Z-Score", height=300)
        st.plotly_chart(fig_z, use_container_width=True)
else:
    st.info("Configure a sector and date range in the sidebar, then click **Run screen + backtest**.")
