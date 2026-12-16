# BayanWin ML review: 2026-12-16 (weekly, Wednesday)

Draws are random. Nothing here raises anyone's chance of winning. This review measures ticket
shape (error distance vs random tickets), health (valid, not stuck, coverage) and honest scoring.
Follows `2026-12-14/REPORT.md` and `2026-12-14b/REPORT.md` (two days ago).

Snapshot: draws up to Dec 15 (Ultra, Super, 6/42) and Dec 14 (Grand, Mega). Ledger: 712 tickets
(21 new, all Ultra 6/58, made on Dec 15).

## 1. Verdict on earlier changes

| Change | Live tickets since deploy | Verdict |
|---|---|---|
| NashHotFilter hot swap keeps the low/high side (68e4416, Dec 14) | 3 (Ultra only) | **pending**: below the 8-ticket minimum |
| Miro: final ticket is its own (1306c71, Dec 14) | 3 (Ultra only) | **pending**: below the 8-ticket minimum |

What the 3 Miro tickets show so far: the most numbers shared with any one base pick is 2 (rule:
≤ 3). But 19 and 34 are in all three tickets (40, 46, 50 and 53 in two each). Ultra's hottest
numbers are 14 and 22, so the hot cap is working; the repeat now moves to other numbers.
Watch it next week.

## 2. Data health

- Unique draws: 1,665 · 1,797 · 1,789 · 1,794 · 1,789 (Ultra, Grand, Super, Mega, 6/42).
  `/api/stats` `total_draws` matches in all 5 games. No repeated draw dates.
- Ticket labels: 0 of 98 tickets since Dec 9 carry a draw date that had already passed.
- **Accuracy rows (fixed this run, see §4):** in the newest 1,000 accuracy rows per game, 82–97%
  belong to predictions that have 2–6 rows each. These are left over from before the Nov 30 fix:
  each older pick was scored against every draw near its date. New picks get one row, but DRL
  learning and Miro's "historical error by model" still read all of them.
- Grand 6/55 uniformity p 0.007 (other games 0.22–0.99). Third week below 0.01. Hot-10
  carry-over in Grand is 1.143 hits vs 1.091 random: a small gap on 1,797 draws, not a usable
  signal. Keep watching.

## 3. Per game × model

Live, tickets made after the Dec 9 deploy (13 per model, mostly Ultra), error vs random tickets
on the same draws (negative = closer than random):

| Model | Error vs random | Sum z | Note |
|---|---|---|---|
| Miro | −19.1% | +0.17 | best; built from the others' picks |
| XGBoost | −17.5% | +0.00 | |
| AnomalyDetection | −15.6% | +0.00 | shape reference |
| DecisionTree | −9.1% | −0.14 | |
| DRL | −3.7% | −0.38 | repeated a ticket on Dec 15 (below) |
| NashHotFilter | −1.2% | −0.18 | change from Dec 14 still pending |
| MarkovChain | −0.9% | −0.19 | |

rand≤ on all ledger tickets (old and new tickets mixed; full tables in `analysis.md`):

| Model | Ultra | Grand | Super | Mega | 6/42 |
|---|---|---|---|---|---|
| AnomalyDetection | 0.01 | 0.05 | 0.17 | 0.01 | 0.05 |
| Miro | 0.05 | 0.11 | 0.12 | 0.85 | 0.01 |
| XGBoost | 0.38 | 0.10 | 0.38 | 0.97 | 0.00 |
| DecisionTree | 0.56 | 0.25 | 0.84 | 0.55 | 0.06 |
| NashHotFilter | 0.48 | 0.34 | 0.65 | 0.87 | 0.25 |
| DRL | 0.51 | 0.94 | 0.68 | 0.60 | 0.22 |
| MarkovChain | 0.99 | 1.00 | 0.89 | 0.96 | 0.96 |

These mixed numbers still show the old tickets (MarkovChain before Dec 9, DRL before Dec 4).
The live table above is the one to judge on.

Code-level notes:
- **AnomalyDetection**: samples from the real draw distribution and rejects outliers, so its
  shape matches real draws (sum z ≈ 0 in every game). Nothing to change.
- **XGBoost**: samples from model probabilities and keeps the ticket whose sum is closest to the
  median (Dec 2). Live −17.5%; Mega mixed rand≤ 0.97 is older tickets.
- **DecisionTree**: sum band 25th–75th (Dec 9). Live −9%, healthy.
- **MarkovChain**: sum band resampling (Dec 9) fixed the low sums (live sum z −0.19, was
  −0.8 to −1.5). Now about as close as a random ticket. Gap sampling is close to uniform by
  design, so this is not a bug.
- **NashHotFilter**: the Dec 14 swap change is still waiting for live tickets. Super still uses
  a fixed wheel (10 of 49 numbers, hot share 0.84). That needs Jonel's call (§6).
- **DRL**: the backtest is healthy (below). Live, it made the same ticket twice in a row on Dec 15
  (05 15 37 39 40 56, 10:39 and 14:39 UTC) and repeated its Dec 13 ticket on Dec 15 at 02:35.
  Its 1,000 possible tickets are fixed (one per action), and the final pick samples from the
  top 30 with T = 0.1. If one action leads clearly, it gets picked again. In the backtest the
  same-data rerun repeats 7% of the time (Grand 15%). Live repeat since Dec 4 is 1 of 21
  back-to-back pairs, inside the 0.1 rule. Its learning data changed this run, so I left its
  pick logic alone to keep one change per model.
- **Miro**: see §1.

## 4. Change this run: DRL and Miro read one accuracy row per prediction

From last week's queue (item 4). This is not a model tuning; it fixes the feedback data the two
learning parts read.

- New `backend/utils/accuracy_rows.py` `own_draw_rows(accuracy, predictions, results)`: for each
  prediction, it keeps only the row scored against that prediction's own draw (the first 9 PM
  Manila draw after `created_at`, same rule as the accuracy job since Dec 2). Rows it cannot
  pair are dropped. Nothing is deleted in the database.
- `DRLAgent.learn_from_accuracy_records` filters with it (`OWN_DRAW_ROWS_ONLY = True` at the top
  of `drl_agent.py`).
- `prediction_council.historical_model_stats` (Miro's `historical_error_by_model`) filters with
  it. If results cannot be read, it returns no history instead of the mixed rows.

Effect on this week's rows (ledger-known predictions, `accuracy_filter_impact.json`):

| Game | Rows before → after | Model ranking Miro was shown → now |
|---|---|---|
| Ultra | 365 → 218 | DRL 4th → 6th, NashHotFilter 7th → 4th |
| Grand | 274 → 61 | XGBoost 2nd → 1st |
| Super | 250 → 86 | DecisionTree 6th → 7th |
| Mega | 329 → 100 | NashHotFilter 2nd → 5th, DRL 3rd → 2nd |
| 6/42 | 314 → 72 | Miro 1st → 3rd, XGBoost 3rd → 1st |

Backtest: the prediction path is unchanged, so there is no before/after. DRL walk-forward,
20 draws per game, as a health check: error 20.26 vs 23.05 for random tickets (rand≤ 0.12),
sum z −0.02, repeat 0.03, same-data rerun 0.07, coverage 0.87, 0.46 s per ticket, 0 invalid.
XGBoost: 19.92 (rand≤ 0.06), repeat 0, 1.77 s.

New tests `tests/ml/test_accuracy_rows.py` (6): own-draw row only, after-9-PM picks belong to the
next draw, duplicate draw rows, `historical_model_stats` and DRL skip neighbour-draw rows. The
DRL test fails when `OWN_DRAW_ROWS_ONLY = False`.

## 5. Tests and deploy

- Unit: 117/117 passed.
- Backtest: `backtest_slow_baseline.json` (DRL, XGBoost, 20 draws, all valid, see §4). I also
  started a 150-draw run of the four fast models as information (they were not changed). It
  had no result after 105 minutes, so I stopped it. Nothing depended on it. Next week, run it
  per model in parallel.
- E2E: api.spec 8/8 on the candidate (dry-run predict Grand and Mega, all six models valid,
  nothing saved). site.spec + adsense.spec 12/12 on https://bayanwin.net after the switch.
- Commit 561d8fb. Cloud Run lof-backend-00035-kev at 100% (was 00033-lah). Frontend unchanged.

## 6. Next week queue

1. Judge NashHotFilter (Dec 14) on ≥ 8 live tickets: Ultra sum z within ±0.3, error vs random
   below 0; Mega sum z not below −0.3.
2. Judge Miro (Dec 14b) on ≥ 8 live tickets: max shared with one base pick ≤ 3, hottest-5 ≤ 1,
   and no single number in more than half of its tickets (19 and 34 are in 3 of 3 so far).
3. Judge this run's accuracy filter: `historical_error_by_model` counts equal one per scored
   prediction; DRL live error vs random and sum z not worse than −3.7% / −0.38.
4. DRL repeats: if live back-to-back repeats go above 0.1, raise `FINAL_PICK_TEMPERATURE`
   (0.1 → 0.2) or exclude the previous ticket's action; measure with the backtest
   `rerun_same_rate`.
5. Only Ultra got new tickets this week (Dec 15). The other four games have had no new tickets
   since Dec 12, so live verdicts there will be slow.
6. Jonel's call, still open: NashHotFilter's fixed Super wheel, and deleting the old duplicate
   accuracy rows and draw rows in InstantDB (the readers now ignore them).
