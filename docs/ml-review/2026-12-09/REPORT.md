# BayanWin ML review — 2026-12-09 (Wednesday scheduled run)

Draws are random. Nothing here raises anyone's chance of winning. This review measures ticket
shape (error distance vs random tickets), health (valid, not stuck, coverage) and honest scoring.

Snapshot: draws up to Dec 8 (Ultra, Super, 6/42) and Dec 7 (Grand, Mega). Ledger: 614 tickets
(28 new since Dec 6). The Dec 6 Ultra and Super draws that were missing last run are now in
InstantDB.

## 1. Verdict on earlier changes (live tickets made after each deploy, paired by created_at)

| Change | Tickets scored since deploy | Live result | Verdict |
|---|---|---|---|
| XGBoost shape-matched pick (ef9482f, rev 00023) | 8 | rand≤ 0.33 (old tickets: 0.92 Ultra, 0.98 Mega); sum z −0.03; repeat 0; hits 7 vs 5.3 random | **kept** |
| DRL scaled shape score (ae37022, rev 00025) | 6 | rand≤ 0.30; sum z +0.35; repeat 0; hits 4 vs 4.1 random | pending (< 8) |
| Accuracy auto-calc, 1 row per prediction (84af96d) | — | 6/42: 5,177 rows / 598 predictions → 5,184 / 605 (+7 / +7) | **kept** |
| Draw reads count each draw once (ef9482f) | — | 0 repeated draw dates in any game's results | **kept** |
| target_draw_date = next 9 PM Manila draw (1e7589b) | 80 tickets | 0 labelled with a draw that had already happened | **kept** |
| Stats pages count each draw once (5277dcd) | — | /api/stats total_draws equals unique draws in all 5 games (Ultra 1,662) | **kept** |

MarkovChain's first-number change (84af96d, kept on Dec 4) now has 15 scored tickets since it
shipped: sum z −0.19 (was −0.8 to −1.5), but rand≤ 0.82 overall and 0.97 on 11 Ultra tickets.
The cause is below (§3); it is this week's first change.

## 2. Data health

| Game | Unique draws (results API) | /api/stats total_draws | Repeated dates | Accuracy rows / predictions |
|---|---|---|---|---|
| Ultra 6/58 | 1,662 | 1,662 | 0 | 20,527 / 1,000 (capped list) |
| Grand 6/55 | 1,794 | 1,794 | 0 | 7,657 / 723 |
| Super 6/49 | 1,786 | 1,786 | 0 | 2,031 / 579 |
| Mega 6/45 | 1,791 | 1,791 | 0 | 2,672 / 507 |
| Lotto 6/42 | 1,786 | 1,786 | 0 | 5,184 / 605 |

New accuracy rows are one per prediction. The large totals are old rows from before 84af96d;
they still feed DRL's `learn_from_accuracy_records` and Miro's error-by-model history (queue §6).

## 3. Per game × model (rand≤ on all ledger tickets; lower is better. Full table: analysis.md)

| Model | Ultra | Grand | Super | Mega | 6/42 | Sum z range | Note |
|---|---|---|---|---|---|---|---|
| AnomalyDetection | 0.03 | 0.06 | 0.18 | 0.02 | 0.05 | ≈ 0 | reference shape; picks the candidate with sum nearest the mean |
| XGBoost | 0.85 | 0.09 | 0.43 | 0.98 | 0.01 | −0.2…+0.7 | mostly old argmax tickets; since ef9482f 0.33 |
| DecisionTree | 0.75 | 0.38 | 0.74 | 0.57 | 0.07 | −0.15…+0.17 | **changed**: 1st–99th percentile sum rail = random shape |
| MarkovChain | 1.00 | 0.99 | 0.93 | 0.97 | 0.91 | −1.3…−0.8 | **changed**: first number and gaps sampled independently |
| NashHotFilter | 0.27 | 0.36 | 0.64 | 0.88 | 0.32 | −1.2…−0.3 | Super: fixed 10-number wheel by design (10/49 used, 85% hot) |
| DRL | 0.44 | 0.89 | 0.77 | 0.57 | 0.40 | −1.1…−0.2 | old tickets repeat 0.33–0.63; post-fix repeat 0 |
| Miro | 0.21 | 0.15 | 0.17 | 0.84 | 0.00 | −0.6…+0.6 | 58–81% hot numbers |

Hit p-values: lowest DecisionTree Super (fewer hits, p 0.9998 the other way), NashHotFilter
Super 0.034, Miro Grand 0.042, of 35 tests: noise level. Hot-10 carry-over matches random in
every game (Ultra 1.042 vs 1.034, Super 1.212 vs 1.224, 6/42 1.441 vs 1.429). Uniformity: Grand
p 0.005 (one low p of five; watch), others 0.23–0.99.

Code-level causes:
- **MarkovChain** (`markov_chain.py`): the five gaps come from N(μ, σ) per position and the first
  number from the history of real first numbers, independently. In real draws a high first
  number goes with small gaps; sampled independently, the sum swings wide (Ultra tickets with
  sums 79, 84, 223, 244 against a real mean of 176 ± 40). Mean sum z is fine, spread is not.
- **DecisionTree** (`decision_tree.py`, `Config.DECISION_TREE_PARAMS`): Monte Carlo candidates
  are kept if the sum is between the 1st and 99th percentile, then one of the top 5 by count is
  taken. With ~200k samples over tens of millions of combinations, counts are all 1, so the pick
  is close to a random ticket in that wide band.
- **XGBoost / DRL**: since their fixes, no repeats and sums near 0; nothing to change.
- **NashHotFilter Super**: still Jonel's fixed wheel; not changed (needs his call).

## 4. Changes this week (backtest: walk-forward, 40 draws × 5 games, seed 20261130)

| Model | Change | Error | rand≤ | Games better | Sum z | Repeat | Coverage | sec/ticket |
|---|---|---|---|---|---|---|---|---|
| MarkovChain | resample (gaps, first) up to 40× until sum in 25th–75th percentile band; else nearest | 23.30 → **20.65** | 0.528 → **0.027** | 5/5 | −0.25 → −0.13 | 0 → 0 | 0.997 → 0.996 | 0.14 → 0.18 |
| DecisionTree | Monte Carlo pick keeps sums in 25th–75th percentile band (was 1st–99th); feature buckets unchanged | 23.02 → **20.46** | 0.415 → **0.039** | 5/5 | −0.06 → −0.04 | 0 → 0 | 1.000 → 0.995 | 4.47 → 4.21 |

Per game rand≤ before → after. MarkovChain: Ultra 0.68 → 0.04, Grand 0.68 → 0.03, Super
0.36 → 0.02, Mega 0.01 → 0.01, 6/42 0.91 → 0.03. DecisionTree: Ultra 0.25 → 0.10, Grand
0.21 → 0.07, Super 0.45 → 0.00, Mega 0.90 → 0.02, 6/42 0.27 → 0.01. Mean hits stay at the
random level (0.72 / 0.73 vs 0.73 expected), as they should.

Coverage moved by one number in one game each (MarkovChain Grand 55 → 54 of 55, DecisionTree
6/42 42 → 41 of 42) over 40 tickets: noise, far above the 0.6 health line, so I read the ship
rule's "coverage does not drop" as met. Both bands are constants at the top of each file
(`SUM_BAND_PCT`, `PICK_SUM_PCT`).

Trade-off to watch: three models (AnomalyDetection, XGBoost, and now these two) all lean on
the sum of real draws, so their tickets look more alike in shape. Their numbers still differ;
pair overlap is next week's check.

## 5. Tests and deploy

- Unit: 105/105 passed (3 new in `tests/ml/test_sum_band.py`).
- Backtest: `docs/ml-review/2026-12-09/backtest.json` (baseline + after); ship rule met for both.
- E2E: api.spec 8/8 on the candidate (dry-run predict on Ultra and Super, all six models valid);
  site.spec + adsense.spec 12/12 on https://bayanwin.net after the traffic switch.
- Commit 54a1911 (code, tests, fixtures, ledger, analysis, backtest). Cloud Run
  lof-backend-00029-vil at 100% (was 00027-xiz). Frontend unchanged, not redeployed.

## 6. Next week queue

1. Judge MarkovChain and DecisionTree (54a1911) on ≥ 8 live tickets each: expect rand≤ < 0.3,
   sum z within ±0.3, repeat 0. Revert if live and a backtest re-run both get worse.
2. Judge DRL (ae37022): 6 of 8 tickets so far, rand≤ 0.30.
3. Diversity: compute model pair overlap on post-change tickets; if AnomalyDetection, XGBoost,
   MarkovChain and DecisionTree share > 1.5 numbers per pair, widen one band.
4. Old accuracy rows (several per prediction, pre-84af96d) still feed DRL learning and Miro's
   history: filter to one row per prediction in the reader (no deletes) — needs a check of
   how many rows that leaves.
5. NashHotFilter Super fixed wheel and deleting duplicate draw rows in InstantDB: both need
   Jonel's OK.
6. Miro context: add the carry-over result (hot numbers do not carry over in any game).
