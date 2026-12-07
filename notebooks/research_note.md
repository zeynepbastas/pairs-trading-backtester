> Exploratory notes from early experiments. Numbers are from trial runs and not final results.

# Research Note: Sector Pairs Trading Strategy

**Date:** 2026-07-14
**Universe:** US sector equities — banks, energy, airlines, retail (10/8/6/6 tickers
respectively) — 2019-01-01 to 2026-07-01. Walk-forward: 252-day train / 63-day
test windows, rolled forward by the test length (25 total windows per sector).

## 1. Hypothesis

Sector-mate pairs share exposure to common systematic risk factors (rate policy,
regulation, credit cycle). Idiosyncratic price divergence between two names with
long-run cointegrated prices should mean-revert; this strategy monetizes that
reversion while remaining approximately market/sector-neutral.

Banks is used below as the representative example of the methodology. It is
*not* the strongest result — see Section 5 for why.

## 2. Pair selection

- Engle-Granger cointegration p-value threshold: < 0.05
- Half-life filter: finite, between 1 and 60 trading days (a cointegrated pair
  with a 400-day half-life doesn't revert on a tradeable horizon)
- Johansen trace test confirmation: required, 95% significance
- Re-screened independently on every 252-day train window (walk-forward, not a
  single static pair pick) — the lowest-EG-p-value pair passing all three
  filters is selected and traded out-of-sample on the following 63-day window

Example (banks, first window): train period 2019-01-02 to ~2019-12-31 selected
C/PNC (EG p-value 0.0001, half-life 5.7 days). The selected pair changes window
to window as the training data rolls forward — banks alone produced 8 distinct
pairs across its 18 traded windows.

## 3. Signal

- Z-score lookback: 30 days
- Entry threshold: |z| ≥ 2.0
- Exit threshold: |z| ≤ 0.5
- Stop-out threshold: |z| ≥ 4.0 (cointegration relationship may have broken down)
- State machine with hysteresis (different entry/exit thresholds), not a pure
  threshold crossing, to avoid whipsaw at the boundary

## 4. Backtest results (out-of-sample, walk-forward)

| Sector | Sharpe | Ann. return | Max drawdown | Windows w/ tradeable pair |
|---|---|---|---|---|
| Banks | 0.38 | 2.7% | -12.0% | 18 / 25 |
| Energy | 0.56 | 5.5% | -11.0% | 14 / 25 |
| Airlines | -0.62 | -6.7% | -28.0% | 12 / 25 |
| Retail | -0.61 | -5.6% | -11.0% | 6 / 25 |

Turnover and win rate are not computed by the current pipeline (`main()` prints
Sharpe / annualized return / max drawdown / window count only) — not included
here rather than estimated.

## 5. What broke / limitations

**Banks' positive result is not a sector-wide effect — it's one pair.**
PNC/TFC was selected in 5 of the 18 traded windows and includes the single
best window in the sample (+7.0% out of a +12.6% cumulative OOS return).
Re-running the walk-forward with PNC/TFC excluded from the candidate universe
flips the sign: Sharpe goes from 0.38 to **-0.30**, annualized return from
2.7% to **-2.8%**, and max drawdown widens from -12.0% to **-17.9%** (16/25
windows still traded). The rest of the banks universe, on its own, loses
money. Treat the "banks edge" as one repeatedly-recurring statistical
relationship over 2022-2024, not evidence that bank-sector pairs generically
cointegrate and trade profitably.

**Energy is the one sector with credible evidence of a broad edge.** Its most
frequent pair, COP/MPC, was selected in only 3 of 14 traded windows (vs.
PNC/TFC's 5 of 18) and excluding it leaves the result intact rather than
flipping it: Sharpe 0.56 → **0.41**, return 5.5% → **3.9%**, drawdown -11.0% →
**-11.6%** (13/25 windows). Gains are spread across several distinct pairs
(EOG/VLO, COP/SLB, COP/EOG, MPC/XOM, SLB/VLO, VLO/XOM, CVX/XOM) rather than one
relationship. This is the only sector where the same-pair-exclusion test
doesn't materially change the conclusion.

*Parameter sensitivity check:* sweeping entry_z ∈ {1.5, 2.0, 2.5, 3.0} and
lookback ∈ {20, 30, 45, 60} (exit_z/stop_z held fixed) shows Sharpe is stable
at 0.44–0.73 across entry_z 1.5–2.5 and lookback 30–45 — the reported baseline
(entry=2.0, lookback=30, Sharpe 0.56) sits inside that plateau, not at a lucky
edge. The grid's nominal maximum, entry=3.0/lookback=30 (Sharpe 0.98), is a
small-sample artifact rather than a better setting: that combination only had
an open position on 62 of 882 out-of-sample days, and should be discarded, not
adopted.

**Airlines' loss is real but its magnitude is inflated by one outlier
window.** The 2024-10-04 test window (pair ALK/DAL) alone lost -11.8%, or 63%
of the sector's entire -18.9% cumulative OOS loss. Excluding ALK/DAL from the
candidate universe and re-running: Sharpe improves from -0.62 to **-0.28**,
return from -6.7% to **-3.0%**, drawdown from -28.0% to **-18.3%** (11/25
windows). Airlines remains net negative either way — this is not a
single-pair-driven false negative the way banks was a single-pair-driven false
positive — but a third of the reported loss traces to one window, not a
uniform sector-wide breakdown of mean reversion.

**Retail is inconclusive, not confirmed negative.** Only 6 of 25 windows found
a pair passing the EG p-value, half-life, and Johansen filters at all — most
quarters, nothing qualified. A -0.61 Sharpe built on 6 out-of-sample quarters
is too small a sample to treat as a real negative signal; it more likely
reflects the strategy simply not finding tradeable structure in this universe
most of the time. Don't read this as "retail pairs don't cointegrate" — read
it as "we don't have enough evidence yet."

**Methodological note:** the banks result is the clearest illustration of why
the same-pair-exclusion test matters — a headline Sharpe ratio computed across
a walk-forward sample can look like a sector-wide edge while actually being
carried by a single recurring relationship. This test should be standard
practice before trusting any of these numbers, not an optional follow-up.

## 6. Next steps

- Identify what happened around the 2024-10-04 window for ALK/DAL specifically
  (earnings surprise, capacity/schedule change, M&A chatter, fuel-hedge
  divergence) — a -11.8% single-quarter move on a supposedly mean-reverting
  spread suggests a relationship break, not noise, and understanding the cause
  would clarify whether it was foreseeable (e.g. a screenable event) or not.
- Test whether energy's edge holds outside 2019-2026 (e.g. run the same
  walk-forward on 2010-2019) as a further robustness check — a single ~7-year
  sample, even with the exclusion test passing, is not enough to rule out
  regime-specific luck (this window includes the 2020 oil price collapse and
  2022 energy crisis, both unusually volatile periods for this sector).
- Consider widening the universe beyond single-sector pairs (e.g.
  cross-sector pairs with correlated but not identical risk factors) — the
  single-sector constraint may be both the source of genuine cointegration
  (shared regulation/input costs) and a source of concentration risk (all
  candidate pairs move together in a sector-wide shock, as seen in airlines
  2020 and energy 2020/2022).
