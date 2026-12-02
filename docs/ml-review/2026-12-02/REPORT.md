# BayanWin weekly ML review — 2026-12-02

Lottery draws are random. Nothing below raises anyone's chance of winning. What this
review measures and improves is ticket *shape* (error distance vs random tickets, the
app's own metric), health (valid, not stuck, good coverage) and honest feedback loops.

This run came two days after the first one (2026-11-30), so only **one new draw per game**
has happened since last week's changes shipped.

## 1. Verdict on last week

New live tickets since `lof-backend-00019-diy` went live (2026-11-30 10:03 UTC): 3 per model, all in
Ultra 6/58, scored against one draw (2026-12-01). Every change needs ≥ 8, so **all three stay `pending`**.
The backtest was re-run on this week's data to check that the effects hold:

| Change (84af96d) | Backtest re-run, old flags → current | Verdict |
|---|---|---|
| MarkovChain first number from history | error 26.72 → **23.77**, rand≤ 0.970 → **0.575**, sum z −1.01 → **−0.17**, coverage 0.973 → 0.988 | pending (holds) |
| DRL private RNG + top-10 sampled pick | error 29.93 → **25.66**, rand≤ 0.705 → 0.704, repeat 0.379 → **0.063**, rerun-same 1.00 → **0.09**, coverage 0.514 → **0.794** | pending, **watch**: rand≤ got worse in 2 games on this re-run (Mega 0.17 → 0.60, Lotto 6/42 0.39 → 0.60). Last week it was 1 game. Error still improved in 3 of 5 games and on average. |
| Accuracy auto-calc, one row per prediction | Ultra 6/58: 26 rows written since deploy, 26 distinct predictions, max 1 row each, each scored against the first draw after it (2026-12-01) | pending (working as designed) |

## 2. Data health

| Game | Rows in DB (read-only paging) | Unique draws | Max copies of one draw | `/api/stats` total_draws | Accuracy rows / predictions |
|---|---|---|---|---|---|
| Ultra 6/58 | ≥ 5,998 (hit the 60-page read limit) | 1,659 | 9 | 5,000 (cap) | 20,468 / 1,000 |
| Grand 6/55 | n/a (not paged this week) | 1,791 | — | 5,000 (cap) | 7,644 / 716 |
| Super 6/49 | — | 1,783 | — | 1,783 | 1,996 / 565 |
| Mega 6/45 | — | 1,788 | — | 3,043 | 2,672 / 507 |
| Lotto 6/42 | 2,778 | 1,783 | 3 | 2,778 | 5,177 / 598 |

- **Duplicate draw rows confirmed.** Same date, same six numbers, different row ids. No date has
  two *different* results, and the newest duplicate is from 2026-09, so new draws are no longer
  being duplicated. Models read every row, so some old draws counted up to 9× in frequencies,
  Markov transitions and XGBoost/DecisionTree training.
  **Fixed on read** (`utils/draw_dedupe.py`, used by `get_historical_data` and `calculate_frequency`):
  each (date, numbers) pair counts once. Limited reads ask for 10× the rows, so `limit=N` still
  gives N distinct draws. **No rows were deleted.** Deleting them from InstantDB is for Jonel to approve.
  `/api/stats` and the charts still count the copies (total_draws 5,000 for Ultra). Queued.
- The backtest fixtures were already deduped, so the backtest numbers are not affected by this fix.
  It makes production read the same data the backtest tests.
- Old accuracy rows (several per prediction, from before 84af96d) are still in the DB and still feed
  DRL and Miro until they age out of their windows.

## 3. Per game × model (live tickets)

Full tables: `analysis.md` / `analysis.json`. About 9–20 scored tickets per model per game, almost all
from **before** last week's changes, so this mostly describes the old code. Hit counts are noise:
XGBoost 6/58 (p = 0.0001 on 9 tickets) is the only low p-value out of 35 tests and comes from 2 lucky
tickets. Uniformity holds in 4 of 5 games (Grand 6/55 p = 0.005, as last week). Hot-10 carry-over
equals random in every game (e.g. 6/42: 1.442 vs 1.429).

rand≤ (lower is better) by game 6/58 · 6/55 · 6/49 · 6/45 · 6/42:

| Model | rand≤ | sum z | repeat | numbers used | Code-level reading |
|---|---|---|---|---|---|
| AnomalyDetection | 0.14 · 0.04 · 0.17 · 0.01 · 0.10 | ≈ 0 | 0–0.08 | 35–50 | Monte Carlo candidates filtered by the historical sum band. Still the best calibrated; this week's XGBoost fix uses the same idea (sum filter). |
| DecisionTree | 0.72 · 0.28 · 0.65 · 0.48 · 0.09 | +0.1 to +0.2 | 0 | 36–48 | Frequency sampling plus noise. Close to random. Fed duplicated frequencies until today. |
| XGBoost | 0.68 · 0.07 · 0.87 · 0.98 · 0.02 | −0.4 to +0.7 | **0.15–0.39** | 30–41 | Top-6 argmax of `predict_proba`: same data, same ticket. Its feature row is mostly a constant (all-time frequency, identical for every training row). **Changed this week.** |
| MarkovChain | 0.53 · 0.94 · 0.93 · 0.97 · 0.85 | −0.8 to −1.5 | 0 | 35–47 | Old tickets (always started at 1). Fixed 2026-11-30; live data does not show it yet. |
| NashHotFilter | 0.32 · 0.24 · 0.88 · 0.90 · 0.34 | −0.3 to −1.1 | 0–0.15 | **10/49 in Super** | Fixed 8-ticket wheel in Super 6/49 (by design), 87% hot share. Unchanged. |
| DRL | 0.31 · 0.95 · 0.88 · 0.70 · 0.49 | −0.25 to −1.07 | **0.36–0.67** | 16–27 | Old tickets (argmax + shared-RNG reseed). Fixed 2026-11-30; 3 new tickets only. |
| Miro | 0.19 · 0.09 · 0.62 · 0.74 · 0.00 | −0.6 to +0.5 | 0 | 21–42 | 54–82% hot-10 share although carry-over shows no signal. Overlaps 1.9–2.2 numbers with Nash, Anomaly and DRL in Ultra (it is the chair, partly by design). Unchanged; queued. |

## 4. Changes this week (1 model + 1 data fix)

**XGBoost — sampled, shape-matched final pick** (`FINAL_PICK_MODE="sample_shape"`, `PICK_TEMPERATURE=2.5`, `PICK_CANDIDATES=30`).
Instead of the 6 highest probabilities, draw 30 tickets from the model's probabilities (raised to 1/2.5, which
flattens them) and keep the one whose sum is closest to the median sum of real draws.

Walk-forward backtest, last 20 draws per game, seed 20261130, fixtures from this snapshot; means over 5 games:

| Variant | error | random | rand≤ | sum z | repeat | rerun-same | coverage | sec |
|---|---|---|---|---|---|---|---|---|
| argmax (before) | 24.05 | 23.88 | 0.545 | +0.16 | 0 | **1.00** | 0.924 | 3.6 |
| sample only, T=1 | 22.29 | 23.88 | 0.272 | +0.10 | 0 | 0 | 0.917 | 3.6 |
| sample + shape, T=1 | 21.03 | 23.88 | 0.092 | +0.01 | 0 | 0 | 0.918 | 3.6 |
| sample + shape, T=1.5 | 20.69 | 23.88 | 0.078 | +0.00 | 0 | 0 | 0.926 | 2.2 |
| **sample + shape, T=2.5 (shipped)** | **20.79** | 23.88 | **0.079** | **−0.01** | 0 | **0** | **0.930** | 2.2 |

Per game, rand≤ before → after: 6/58 0.151 → 0.040 · 6/55 0.397 → 0.039 · 6/49 0.920 → 0.107 · 6/45 0.802 → 0.088 · 6/42 0.457 → 0.123.
Ship rule: error −13.6%; rand≤ better in all 5 games; no invalid tickets; repeat 0; coverage up (T=1 dropped it
slightly, so T=1 was not shipped); runtime well inside the README's 6–10 s. **Passed.**

Honest reading: at T=2.5 the XGBoost probabilities are nearly flat, so most of the gain comes from the sum
filter, not from XGBoost "knowing" anything. That is expected: the draws are random. T=2.5 was picked from three
values on 20-draw windows, so some of the gap between T=1.5 and T=2.5 is noise.

**Data — dedupe repeated draw rows on read.** See §2. Unit-tested (`tests/ml/test_draw_dedupe.py`).

**Tests added:** XGBoost in the not-stuck contract test; `test_xgboost_rerun_varies` (4 reruns on one trained
model must not all match).

## 5. Tests and deploy

- Unit: **89 passed** (59 Jev + 30 ML), 0 failed.
- Backtest: ship rule passed for XGBoost (above). Results for all runs: `backtest.json`.
- E2E `api.spec` against the no-traffic candidate: **8/8 passed** (dry-run predict Lotto 6/42 and Grand 6/55,
  ~70 s each). Extra manual dry-run on Ultra 6/58 (most duplicate rows): all 7 models valid, 63 s.
  Checked before and after: the newest prediction id per game did not change, so nothing was written.
- E2E `site.spec` on https://bayanwin.net after traffic moved: **1/1 passed**.
- Commit **ef9482f** on `main` (this report is in the next commit). Image `gcr.io/bayanwin-494212/lof-backend:ef9482f`.
- Cloud Run: **lof-backend-00021-raj** at 100%. Previous: `lof-backend-00019-diy` (rollback:
  `gcloud run services update-traffic lof-backend --project bayanwin-494212 --region asia-southeast1 --to-revisions lof-backend-00019-diy=100`).
- No frontend change; no env vars or secrets touched.

## 6. Next week queue (ranked)

1. **Judge MarkovChain, DRL, XGBoost** on live tickets (need ≥ 8 scored each, per game where possible).
   Confirm: Markov sum z within ±0.4; DRL repeat < 0.1, numbers used > 0.6·N; XGBoost repeat < 0.1, live rand≤
   not worse. **DRL first**: if the re-run backtest again shows rand≤ worse in 2+ games, look at its sum bias
   (z −0.33) before deciding keep/revert.
2. **Stats endpoint counts duplicate rows** (`/api/stats` total_draws 5,000 for Ultra; hot/cold computed on
   duplicated rows). Apply `dedupe_draws` there and in `gaussian_summary` / `graph_aggregates`. Confirm:
   total_draws = unique draws. Frontend-visible, so run `site.spec`.
3. **Delete duplicate rows in InstantDB**: needs Jonel's OK. Count is above (Ultra ≥ 4,339 extra rows).
4. **Miro context**: add the carry-over result so the chair stops treating "hot" as signal. Confirm: Miro hot-10
   share closer to random, live rand≤ not worse.
5. **XGBoost features**: the all-time frequency block is the same for every training row, and `prev_row` is the
   *newer* draw (data is newest-first). Fix only if a backtest shows it matters; the draws are random either way.
6. **DRL warm-start weights committed to git** (unchanged from last week).
7. Frontend hydration error #422 on the home page (allowed in `site.spec` for now).
8. E2E rotation picked the same two games as last week (`week % 5` index); make it rotate.
