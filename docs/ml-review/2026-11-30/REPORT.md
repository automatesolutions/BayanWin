# BayanWin weekly ML review — 2026-11-30 (first run)

Lottery draws are random. Nothing below raises anyone's chance of winning. What this
review measures and improves is ticket *shape* (error distance vs random tickets, the
app's own metric), health (valid, not stuck, good coverage) and honest feedback loops.

## 1. Verdict on last week

First run: no earlier changes to judge. The experiment log starts in `docs/ml-review/CHANGELOG.md`.

## 2. Data health

| Game | Unique draws (results API, deduped by date+numbers) | `/api/stats` total_draws | Accuracy rows / predictions (diagnostics) |
|---|---|---|---|
| Ultra 6/58 | 1,658 | 5,000 | 20,442 / 1,000 |
| Grand 6/55 | 1,790 | 5,000 | 7,644 / 716 |
| Super 6/49 | 1,782 | 1,782 | 1,996 / 565 |
| Mega 6/45 | 1,787 | 3,042 | 2,672 / 507 |
| Lotto 6/42 | 1,782 | 2,777 | 5,177 / 598 |

- **Duplicate draw rows.** Stats counts are higher than unique draws in 4 of 5 games (5,000 looks like a
  query cap). The DB most likely holds the same draw several times. Models read through
  `get_historical_data` (limit 10,000), so duplicated draws count extra in frequencies and Markov
  transitions. **Not fixed this week.** It needs a read-only count of duplicate rows per game first.
  Removing them from production is a data change for Jonel to approve.
- **Accuracy rows.** Cause found in `auto_calculate_accuracy_for_new_results`: each draw was scored against
  *every* prediction from the 7 days before it, so each pick got 2–3 rows (and more with duplicate draw rows).
  DRL `learn_from_accuracy_records` and Miro's error-by-model learn from these rows.
  **Fixed:** new `first_draw_after()`. Each prediction is scored once, against the first draw after it.
  Duplicate draw rows for one date are ignored, and a prediction that already has a row is skipped.
  Existing rows were **not** deleted, so old rows still feed DRL and Miro until they age out of the window.
- `target_draw_date` is still the run date, not the next draw date (`_prediction_pipeline`). Left as is,
  because the matcher treats it as "prediction date".

## 3. Per game × model (live tickets, re-scored from raw data)

Full tables: `analysis.md` / `analysis.json` in this folder. Each model has about 14–16 scored tickets per game, so hit
counts are noise. No model's hits differ from random in a way that holds up: the lowest p-values (XGBoost 6/58 p=0.006,
Miro 6/55 p=0.011) come from 7 and 16 tickets, out of 35 tests. Uniformity holds in 4 of 5 games (Grand 6/55 p=0.006).
"Hot-10" carry-over equals random in every game (e.g. 6/42: 1.441 vs 1.429 expected).

Error vs random (`rand≤`, lower is better), by game 6/58 · 6/55 · 6/49 · 6/45 · 6/42:

| Model | rand≤ | sum z | repeat | numbers used | What the code explains |
|---|---|---|---|---|---|
| AnomalyDetection | 0.12 · 0.04 · 0.15 · 0.01 · 0.10 | ≈0 | 0–0.08 | 35–48 | Monte Carlo candidates filtered by the historical sum/product band. Best calibrated; the reference for shape. |
| DecisionTree | 0.82 · 0.26 · 0.64 · 0.48 · 0.10 | +0.1 to +0.2 | 0 | 36–45 | Frequency-probability sampling plus noise. Mixed, close to random. |
| XGBoost | 0.78 · 0.07 · 0.89 · 0.97 · 0.02 | −0.4 to +0.7 | 0.15–0.39 | 29–41 | **Backtest: rerun on the same data gives the identical ticket 100% of the time** (deterministic once trained). Next week's lead. |
| MarkovChain | 0.43 · 0.94 · 0.94 · 0.96 · 0.84 | **−0.8 to −1.5** | 0 | 35–44 | `deltas_to_numbers` was called with `start_offset=0` first, which always succeeds, so **every ticket started at 1**. Fixed this week. |
| NashHotFilter | 0.40 · 0.26 · 0.88 · 0.88 · 0.34 | −0.3 to −1.1 | 0–0.15 | **10/49 in Super** | Super 6/49 uses a fixed 8-ticket wheel (`SMART_WHEEL_6_49`) with hot swaps, which is why it has 87% hot share and 10 numbers. That follows its stated design, but the fixed wheel is why coverage is so low. |
| DRL | 0.34 · 0.95 · 0.88 · 0.70 · 0.48 | −0.25 to −1.07 | **0.36–0.67** | **16–27** | Warm-start weights are committed to git and baked into the image, the final pick was an argmax, and `_action_to_numbers` reseeded the **shared** NumPy RNG. See §4. |
| Miro | 0.13 · 0.11 · 0.63 · 0.76 · 0.0005 | −0.6 to +0.5 | 0 | 21–42 | 54–82% hot-10 share. The LLM leans on "hot" numbers although carry-over shows no signal. Not changed (needs LLM calls to test); queued. |

## 4. Changes this week (2 models + 1 data fix)

Walk-forward backtest (`backend/tests/ml/backtest.py`), last 40 draws per game (20 for DRL/XGBoost), fixed seeds,
fixture data from this snapshot. Baseline = old behaviour via the tunable flags (identical code path).
Averages over 5 games; full numbers are in `backtest.json`.

**MarkovChain — first number sampled from history** (`FIRST_NUMBER_FROM_HISTORY`)

| | error | random | rand≤ | sum z | repeat | rerun-same | coverage | sec |
|---|---|---|---|---|---|---|---|---|
| before | 27.41 | 23.62 | 0.969 | −1.16 | 0 | 0.02 | 0.950 | 0.16 |
| after | **23.75** | 23.62 | **0.551** | **−0.28** | 0 | 0.02 | 0.993 | 0.15 |

Error improved in all 5 games, and rand≤ got worse in none. Error is now at random level, not better (the deltas
themselves still carry some low bias: sum z −0.28). Ship rule: passed.

**DRL — private RNG for action→ticket, final pick sampled from top 10** (`ISOLATE_TICKET_RNG`, `FINAL_PICK_TEMPERATURE=0.1`)

| | error | random | rand≤ | sum z | repeat | rerun-same | coverage | sec |
|---|---|---|---|---|---|---|---|---|
| before | 29.53 | 23.88 | 0.726 | −0.70 | 0.389 | **1.00** | 0.489 | 0.31 |
| after | **24.43** | 23.88 | **0.570** | **−0.30** | 0.095 | 0.09 | 0.776 | 0.39 |

rand≤ got worse in 1 game (Mega 6/45: 0.26 → 0.61, allowed by the rule). Runtime is far inside the README's
20–40 s budget. The same action still maps to the same ticket (verified). Ship rule: passed. Side effect: the reseed
made the other models' NumPy draws partly deterministic when they ran in parallel with DRL. That is now gone.

**Accuracy auto-calc — one row per prediction** (see §2). Unit-tested (`tests/ml/test_accuracy_matching.py`).

**Infrastructure added:** `POST /api/predict/{g}?dry_run=true` (runs everything, writes nothing, Miro uses the
deterministic vote), `backend/tests/ml/` (fake DB with `as_of`, backtest, contract tests, fixtures),
`e2e/` (Playwright `api.spec.ts`, `site.spec.ts`), `docs/ml-review/predictions_ledger.jsonl` (500 rows).

## 5. Tests and deploy

- Unit: **85 passed** (59 Jev + 26 ML contract/accuracy). One Jev test (`test_first_choice_ok_and_logged`) failed once
  on the very first cold run and then passed 4 times in a row. It looks like a pre-existing timing flake.
- Backtest: ship rule passed for both changed models (above).
- E2E `api.spec` against the no-traffic candidate: **8/8 passed**, including dry-run predict for Lotto 6/42 and Grand 6/55
  (~70 s each, all six core models valid). Checked afterwards: no new prediction rows were written.
- E2E `site.spec` on https://bayanwin.net after traffic moved: **passed**. Known, pre-existing: React hydration
  error #422 in the console on the prerendered home page (React falls back to client rendering). The spec
  allows #418/#422/#423/#425 for now; see queue.
- Commit **84af96d** on `main` (this report is in the next commit). Image `gcr.io/bayanwin-494212/lof-backend:84af96d`.
- Cloud Run: **lof-backend-00019-diy** at 100%. Previous: `lof-backend-00018-wbw` (rollback:
  `gcloud run services update-traffic lof-backend --project bayanwin-494212 --region asia-southeast1 --to-revisions lof-backend-00018-wbw=100`).
- No frontend change; no env vars or secrets touched.

## 6. Next week queue (ranked)

1. **Judge MarkovChain and DRL** on new live tickets (need ≥8 scored each). Confirm with: sum z within ±0.4 (Markov),
   repeat < 0.1 and numbers used > 0.6·N (DRL), live rand≤ not worse. Re-run the backtest.
2. **Duplicate draw rows**: read-only count per game (results with the same draw_date). If confirmed, fix ingest
   so it cannot insert duplicates, and ask Jonel before deleting rows. Confirm with: stats total_draws = unique draws.
3. **XGBoost stuck on rerun** (backtest rerun-same 1.0; live repeat 0.15–0.39). Look at how it turns class scores into a
   ticket. Confirm with: rerun-same < 0.1 and rand≤ not worse.
4. **DRL warm-start weights committed to git** (`backend/models/drl_warm_start_*.weights.h5`). Every cold start loads
   the same weights, and runtime saves are lost on restart. Decide: stop shipping them, or treat them as versioned artifacts.
5. **Miro context**: add the carry-over result (hot-10 hits the next draw at the random rate) so the chair stops
   treating "hot" as signal. Confirm with: Miro hot-10 share closer to random, live rand≤ not worse.
6. **MarkovChain deltas** still lean low (sum z −0.28). Check the `max(1, …)` clipping in `_sample_from_distribution`.
7. Frontend: fix the hydration mismatch (#422) on the home page, then remove the allowance in `e2e/site.spec.ts`.
