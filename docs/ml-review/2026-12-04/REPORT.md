# BayanWin ML review — 2026-12-04 (manual run after new draws)

Draws are random. Nothing here raises anyone's chance of winning. This review measures ticket
shape (error distance vs random tickets), health (valid, not stuck, coverage) and honest scoring.

New draws since 2026-12-02: Ultra 6/58 Dec 4 (07 17 26 32 47 51), Grand Dec 2, Super and
Lotto 6/42 Dec 3, Mega Dec 4. Ledger: 558 tickets (24 new).

## 1. Verdict on earlier changes (live tickets made after each change, paired by created_at)

| Change | Tickets since ship | Live result | Verdict |
|---|---|---|---|
| MarkovChain first number from history (84af96d) | 9 | sum z **+0.01** (old tickets −0.8 to −1.5); random as good 0.57 (old 0.9–1.0); repeat 0 | **kept** |
| DRL private RNG + sampled pick (84af96d) | 9 | repeat **0.11** (old 0.36–0.67); sum z −0.11; random as good 0.55 | **kept** (shape still lags: changed again below) |
| XGBoost sampled shape-matched pick (ef9482f) | 4 | sum z −0.02, repeat 0, random as good 0.32 | pending (< 8) |
| Draw dedupe on read (ef9482f) | — | fixtures and live reads agree (1,660 unique Ultra draws) | pending |
| Prediction dates / pairing (1e7589b) | — | new rows carry the next draw date | pending |

## 2. Data health

Unique draws per game: 1,660 · 1,792 · 1,784 · 1,790 · 1,784 (Ultra, Grand, Super, Mega, 6/42).
`made_after_labelled_draw` counts only old tickets (Ultra 1–7 per model); tickets made after
1e7589b are dated by the next draw. Duplicate rows in InstantDB still await Jonel's OK to delete.

## 3. Live scorecard (all tickets in the ledger; most are from before the changes)

rand≤ = share of random tickets as close or closer (lower is better). Hit p-values are all
noise-level (lowest: NashHotFilter Super 0.036, Miro Grand 0.042, of 35 tests).

| Model | Ultra | Grand | Super | Mega | 6/42 | Note |
|---|---|---|---|---|---|---|
| AnomalyDetection | 0.06 | 0.05 | 0.16 | 0.02 | 0.08 | best shape, sum z ≈ 0 |
| XGBoost | 0.85 | 0.10 | 0.49 | 0.98 | 0.02 | mostly old argmax tickets |
| DecisionTree | 0.57 | 0.39 | 0.72 | 0.56 | 0.08 | near random |
| MarkovChain | 0.99 | 1.00 | 0.96 | 0.98 | 0.91 | old tickets; new ones fine (§1) |
| NashHotFilter | 0.29 | 0.35 | 0.57 | 0.88 | 0.33 | low sums (z −0.3 to −1.1) |
| DRL | 0.58 | 0.90 | 0.72 | 0.58 | 0.42 | sums low (z −0.25 to −1.07) |
| Miro | 0.35 | 0.16 | 0.17 | 0.86 | 0.00 | 1.00 hits Grand, p 0.04 (noise) |

## 4. Change this week: DRL final pick

**Problem:** DRL's sums run low (backtest z −0.44, live −0.25 to −1.07) and its error is worse
than random (backtest rand≤ 0.67).
**Code cause:** `predict` scores the top-Q candidates as `0.7 × Q + 0.3 × mc_score`, where
`mc_score` is the raw probability of the ticket's exact sum, at most ~0.01. So the sum check
added at most 0.003 and the pick was almost pure Q-value.
**Fix:** `SHAPE_SCORE_SCALED = True` scales the sum score to 0–1 (most common sum = 1), and
`PICK_CANDIDATES = 30` (was 10). Flags at the top of `drl_agent.py`.

Walk-forward backtest, 20 draws per game, fixtures with the new draws, means over 5 games:

| | error | random | rand≤ | sum z | repeat | rerun-same | coverage | echo | sec |
|---|---|---|---|---|---|---|---|---|---|
| before | 26.13 | 23.96 | 0.666 | −0.44 | 0.074 | 0.07 | 0.752 | 0.51 | 0.40 |
| **after** | **22.41** | 23.96 | **0.282** | **−0.13** | 0.021 | 0.05 | **0.845** | 0.78 | 0.40 |

rand≤ per game before → after: Ultra 1.00 → 0.53 · Grand 0.67 → 0.02 · Super 0.64 → 0.07 ·
Mega 0.38 → 0.55 · 6/42 0.64 → 0.24. Ship rule: error −14.2%, worse in 1 game only, no invalid
tickets, repeat 0.02, coverage up, runtime same. **Passed.**

## 5. Tests and deploy

- Unit: **101 passed** (2 new: `test_drl_shape_score.py`).
- E2E `api.spec` on the no-traffic candidate: **8/8** (dry-run Ultra 6/58 and Super 6/49).
- E2E `site.spec` on bayanwin.net: **1/1** (first try failed only because Playwright's browser
  was missing after `npm ci`; installed Chromium and re-ran).
- Commit **ae37022** on `main`. Cloud Run **lof-backend-00025-zez** at 100%.
  Rollback: `gcloud run services update-traffic lof-backend --project bayanwin-494212 --region asia-southeast1 --to-revisions lof-backend-00023-noz=100`.

## 6. Next week queue

1. Judge DRL (this change) and XGBoost on ≥ 8 live tickets each: DRL sum z within ±0.3,
   repeat < 0.1; XGBoost live rand≤ not worse than backtest.
2. NashHotFilter: low sums (z −0.3 to −1.1) and 10/49 coverage in Super. Candidate change.
3. `/api/stats` still counts duplicate rows; apply `dedupe_draws` there.
4. Delete duplicate draw rows in InstantDB: needs Jonel's OK.
5. Miro context: add the carry-over result (hot numbers do not carry over).
