# BayanWin ML review — 2026-12-06 (manual run, Sunday night draws)

Draws are random. Nothing here raises anyone's chance of winning. This review measures ticket
shape (error distance vs random tickets), health (valid, not stuck, coverage) and honest scoring.

New draws since 2026-12-04: **Ultra 6/58 Dec 6: 02 21 29 31 34 38** and **Super 6/49 Dec 6:
07 10 13 31 39 42** (read from pcso.gov.ph at 21:55; not yet in InstantDB, which is filled by
hand from the Sheet, so they were added to the local snapshot only), plus Grand and 6/42 Dec 5
(already in the DB, match PCSO). Ledger: 586 tickets (28 new).

## 0. The tickets made for tonight's draws (paired by created_at)

All were made on Dec 4 between 23:57 and 00:24 Manila, after the Dec 4 draw.

**Ultra 6/58** (random picker: 0.62 hits per ticket on average)

| Model | Ticket | Hits | rand≤ |
|---|---|---|---|
| AnomalyDetection | 05 13 19 40 42 57 | 0 | 0.51 |
| AnomalyDetection | 04 16 **21** **38** 42 55 | 2 | 0.32 |
| DRL | 08 11 17 24 32 43 | 0 | 0.18 |
| DRL | 26 28 32 33 35 55 | 0 | 0.73 |
| DecisionTree | 04 06 09 20 51 57 | 0 | 0.92 |
| DecisionTree | 03 07 43 44 47 57 | 0 | 0.82 |
| MarkovChain | 01 05 14 45 50 58 | 0 | 0.91 |
| MarkovChain | 03 14 18 23 25 50 | 0 | 0.28 |
| Miro | 05 14 19 22 43 57 | 0 | 0.52 |
| Miro | 14 19 22 43 47 55 | 0 | 0.63 |
| NashHotFilter | 14 15 30 49 53 54 | 0 | 0.84 |
| NashHotFilter | 09 10 14 19 30 47 | 0 | 0.47 |
| XGBoost | 05 10 12 **31** 55 58 | 1 | 0.89 |
| XGBoost | 09 10 11 46 47 51 | 0 | 0.80 |

14 tickets, 3 hits in all (0.21 per ticket vs 0.62 random): below random. A random picker does
this badly on about 1 night in 58 (p 0.017); one bad night is not a reason to change code.

**Super 6/49** (random: 0.73 hits per ticket)

| Model | Ticket | Hits | rand≤ |
|---|---|---|---|
| AnomalyDetection | 05 **07** **31** 33 36 38 | 2 | 0.58 |
| DRL | 02 28 30 35 38 45 | 0 | 0.84 |
| DecisionTree | 08 12 26 28 29 30 | 0 | 0.65 |
| MarkovChain | 03 15 18 25 40 41 | 0 | **0.08** (closest shape) |
| Miro | 03 19 28 30 41 45 | 0 | 0.53 |
| NashHotFilter | 03 04 **07** 16 19 41 | 1 | 0.86 |
| XGBoost | **07** **13** 23 28 33 45 | 2 | 0.19 |

7 tickets, 5 hits (0.71 vs 0.73 random): exactly what random tickets get.

## 1. Verdict on earlier changes (live tickets made after each deploy)

| Change | Tickets since deploy | Live result | Verdict |
|---|---|---|---|
| XGBoost sampled shape-matched pick (ef9482f, rev 00023) | 6 | hits 5 vs 4.1 random; rand≤ 0.44; sum z −0.04; repeat 0 | pending (< 8). Ultra rand≤ 0.62 on 4 tickets vs 0.08 in backtest: watch |
| DRL scaled shape score (ae37022, rev 00025) | 4 | rand≤ 0.53; sum z +0.41; repeat 0 | pending (< 8) |
| MarkovChain first number (84af96d) | 13 | rand≤ 0.53; sum z −0.15; repeat 0 | kept (stays good) |

Few new tickets: predictions are only made when someone runs them on the site.

## 2. Data health

Unique draws: 1,661 · 1,793 · 1,785 · 1,790 · 1,785 (Ultra, Grand, Super, Mega, 6/42).
**`/api/stats` still reported 5,000 draws for Ultra and Grand** (first draw 2017-01-27 for
Ultra, real first draw 2015-01-03): it read 5,000 raw rows, which include up to 9 copies of old
draws, so the hot/cold numbers on the site weighed those draws several times. Fixed this run
(§4). Duplicate rows in InstantDB itself still await Jonel's OK to delete.

## 3. Live scorecard (all tickets in the ledger; most are from before the changes)

| Model | Ultra | Grand | Super | Mega | 6/42 | Note |
|---|---|---|---|---|---|---|
| AnomalyDetection | 0.07 | 0.07 | 0.19 | 0.02 | 0.06 | best shape, sum z ≈ 0 |
| XGBoost | 0.92 | 0.11 | 0.42 | 0.98 | 0.00 | mostly old argmax tickets |
| DecisionTree | 0.72 | 0.39 | 0.75 | 0.56 | 0.07 | near random |
| MarkovChain | 0.99 | 1.00 | 0.94 | 0.97 | 0.89 | old tickets; new ones fine (§1) |
| NashHotFilter | 0.37 | 0.35 | 0.64 | 0.88 | 0.33 | Super: fixed 8-ticket wheel, 10/49 numbers |
| DRL | 0.57 | 0.89 | 0.76 | 0.58 | 0.38 | old tickets repeat; new ones repeat 0 |
| Miro | 0.36 | 0.15 | 0.16 | 0.86 | 0.00 | 58–81% hot numbers |

(rand≤ = share of random tickets as close or closer; lower is better. Hit p-values: lowest
NashHotFilter Super 0.034, Miro Grand 0.042, of 35 tests: noise level.)

Code-level notes: NashHotFilter Super draws every ticket from `SMART_WHEEL_6_49`, a fixed
user-provided wheel of 10 numbers (sums 92–158, mean below the real 150), so its coverage and
low sums are by design; it was not changed. Other games use balanced random tickets with
hot swaps.

## 4. Change this run: stats pages count each draw once

`/api/stats/{game}`, `/api/stats/{game}/gaussian` and `utils/gaussian_summary.py` (Miro's sum
bands) now read through `get_unique_results`: the same 10,000-row read with duplicates dropped
that the models already use. No model code changed, so no backtest re-run (fixtures are
already deduped). New test `test_stats_reads_count_each_draw_once`.

## 5. Tests and deploy

Unit 102/102 passed (1 new). Backtest: not re-run (no model code changed). E2E: api.spec 8/8 on the
candidate; site.spec + adsense.spec 12/12 on https://bayanwin.net after the switch.
Commit 5277dcd, Cloud Run lof-backend-00027-xiz at 100%. Candidate check: Ultra stats now
1,660 draws from 2015-01-03 (was 5,000 from 2017-01-27). Frontend unchanged.

## 6. Next week queue

1. Judge XGBoost (ef9482f) and DRL (ae37022) on ≥ 8 live tickets each. XGBoost Ultra live
   rand≤ 0.62 vs backtest 0.08: if it holds with more tickets, check its Ultra sum target.
2. NashHotFilter Super wheel: ask Jonel whether the fixed wheel stays (it is his design).
3. Delete duplicate draw rows in InstantDB: needs Jonel's OK.
4. Miro context: add the carry-over result (hot numbers do not carry over: Ultra 1.042 vs
   1.034 random this week).
