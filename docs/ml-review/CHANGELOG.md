# BayanWin ML experiment log

One row per model change. Status: `pending` (shipped, waiting for live draws), `kept`,
`reverted`, `rejected` (failed the backtest ship rule, never shipped).
Backtest error Δ = mean error distance change, walk-forward, averaged over the 5 games.

| date | model | change | backtest error Δ | status | commit |
|---|---|---|---|---|---|
| 2026-11-30 | MarkovChain | First number of the ticket sampled from the history of real first numbers (it was always 1) | 27.41 → 23.75 (−13.4%) | pending | 84af96d |
| 2026-11-30 | DRL | Private RNG for action→ticket (stops reseeding the shared NumPy RNG); final pick sampled from top-10 with softmax T=0.1 instead of argmax | 29.53 → 24.43 (−17.3%) | pending | 84af96d |
| 2026-11-30 | (data) accuracy auto-calc | Each prediction scored once, against the first draw after it; duplicate draw rows per date ignored | n/a (not backtestable) | pending | 84af96d |
