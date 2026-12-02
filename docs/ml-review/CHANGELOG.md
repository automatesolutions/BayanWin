# BayanWin ML experiment log

One row per model change. Status: `pending` (shipped, waiting for live draws), `kept`,
`reverted`, `rejected` (failed the backtest ship rule, never shipped).
Backtest error Δ = mean error distance change, walk-forward, averaged over the 5 games.

| date | model | change | backtest error Δ | status | commit |
|---|---|---|---|---|---|
| 2026-11-30 | MarkovChain | First number of the ticket sampled from the history of real first numbers (it was always 1) | 27.41 → 23.75 (−13.4%) | pending (2026-12-02: 3 live tickets; re-run backtest 26.72 → 23.77, holds) | 84af96d |
| 2026-11-30 | DRL | Private RNG for action→ticket (stops reseeding the shared NumPy RNG); final pick sampled from top-10 with softmax T=0.1 instead of argmax | 29.53 → 24.43 (−17.3%) | pending (2026-12-02: 3 live tickets; re-run 29.93 → 25.66, but rand≤ worse in 2 games — watch) | 84af96d |
| 2026-11-30 | (data) accuracy auto-calc | Each prediction scored once, against the first draw after it; duplicate draw rows per date ignored | n/a (not backtestable) | pending (2026-12-02: 26 new rows, 1 per prediction, correct draw) | 84af96d |
| 2026-12-02 | XGBoost | Final ticket sampled from model probabilities (T=2.5), best of 30 by sum closest to the median real draw sum, instead of the top 6 (same data gave the same ticket) | 24.05 → 20.79 (−13.6%); rand≤ 0.545 → 0.079, better in 5/5 games | pending | ef9482f |
| 2026-12-02 | (data) draw reads | Repeated copies of one draw (same date + numbers, up to 9×) counted once in `get_historical_data` and `calculate_frequency`; nothing deleted | n/a (fixtures already deduped) | pending | ef9482f |
| 2026-12-02b | (data) prediction dates | target_draw_date = next 9 PM Manila draw of the game (was the server's UTC day); accuracy and analyze.py pair each ticket with the first draw after its created_at. 88/511 live tickets had been labelled with a draw that had already happened; XGBoost 6/58 p 0.0001 → 0.57 once paired correctly | n/a (no model code) | pending | 1e7589b |
