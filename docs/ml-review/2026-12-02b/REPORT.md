# BayanWin ML review — 2026-12-02 (second run, manual)

Draws are random. Nothing here raises anyone's chance of winning. This run was asked for by
Jonel after the Ultra 6/58 draw of Tue 2026-12-01 (**20 24 33 37 39 42**), with his own
8 lines for that draw. It follows this morning's scheduled run (`2026-12-02/REPORT.md`).

## 1. Jonel's 8 lines vs the Dec 1 draw

| Line | Numbers | Hits | Sum (z) | Error | Random tickets as close or closer | Came from |
|---|---|---|---|---|---|---|
| T1-A | 01 16 25 33 40 54 | 1 (33) | 169 (−0.17) | 25.5 | 47% | not in the app's history |
| T1-B | 02 14 16 34 35 42 | 1 (42) | 143 (−0.81) | 27.2 | 55% | not in the app's history |
| T1-C | 34 38 43 47 51 58 | 0 | 271 (**+2.35**) | 31.5 | 74% | not in the app's history |
| T1-D | 05 06 07 11 13 31 | 0 | 73 (**−2.54**) | 51.9 | 100% | **XGBoost**, 2026-11-28 (old code) |
| T2-A | 06 20 22 32 38 41 | 1 (20) | 159 (−0.42) | 19.0 | 18% | DecisionTree, 2026-11-28 |
| T2-B | 07 09 24 25 54 56 | 1 (24) | 175 (−0.02) | 32.2 | 76% | AnomalyDetection, 2026-11-28 |
| T2-C | 01 04 06 13 15 50 | 0 | 89 (**−2.15**) | 52.0 | 100% | NashHotFilter, 2026-11-28 |
| T2-D | 05 17 18 22 35 53 | 0 | 150 (−0.64) | 29.3 | 65% | DRL (old code repeated it 2026-11-20…23) |

- 4 hits over 8 lines. Random lines average 4.97 (0.62 each). P(≥1 hit on a line) = 50%.
- Three lines have sums that only 1–3% of the 1,659 real Ultra draws have (T1-C, T1-D, T2-C).
  Real draws centre on 176 ± 40. Such lines are as likely to win as any other, but they are the
  worst on the app's own error metric.
- **T1-D is an echo**: XGBoost made it on 2026-11-28 and it shares 5, 6, 7, 13 with the
  2026-11-27 draw (05 06 07 13 18 45). The old XGBoost copied the newest draw (see §2).

Stored predictions for Dec 1 (7 tickets, one per model): XGBoost 4 hits, five models 1 hit, DRL 0.
**All 7 were made at 17:19 UTC = 01:19 Manila on Dec 2, after the draw.** They are not
predictions of Dec 1. With the fix below they are scored against Dec 4.

## 2. Found: tickets made after a draw were scored against that draw

`target_draw_date` was `date.today()` on Cloud Run (UTC). A ticket made after the 9 PM Manila
draw and before 8 AM Manila the next day (still the same UTC day) carried the date of the draw
that had just happened. The backend accuracy job was safe (it only scored against later dates), but the label
was wrong, and this skill's `analyze.py` scored by that label. So did anyone reading the label.

- 88 of 511 live tickets (17%) were made after the draw they were labelled for
  (Ultra 37/113, Grand 12/100, Super 16/98, Mega 7/100, Lotto 6/42 16/100).
- XGBoost Ultra 6/58: 1.67 hits per ticket, p = 0.0001 (this morning: "2 lucky tickets") →
  **0.63, p = 0.57** with correct pairing. Grand 6/55: p 0.049 → 0.66. The 2026-11-29 XGBoost
  ticket made after that draw was the draw itself, 6/6.
- Why XGBoost copied: rows are newest-first and some draws were stored up to 9× in a row, so
  training had many (draw → same draw) pairs. This morning's dedupe-on-read removes them.
  Backtest now (deduped fixtures): overlap with the newest draw it saw 0.61 vs 0.73 random.
- Remaining low p-values after the fix (NashHotFilter Super 0.019, DRL Super 0.038, Miro Grand
  0.047) are about what 35 tests give by chance (≈1.75 below 0.05). Not acted on.

**Fix (commit 1e7589b):**
- New `backend/utils/draw_timing.py`: draws at 9 PM Manila; a ticket belongs to the first draw
  held after its `created_at` (naive = UTC).
- `_prediction_pipeline`: `target_draw_date` = next scheduled draw of the game (Jev's
  `jev.toml` draw days). Checked live: Ultra → 2026-12-04, Grand → 2026-12-02, 6/42 → 2026-12-03.
- Accuracy auto-calc pairs each prediction with that draw (by `created_at`), one row each.
- Skill `analyze.py` pairs the same way and reports `made_after_labelled_draw` per model.
- Backtest reports `last_draw_overlap` (echo check).
- Old rows are not rewritten; their wrong labels stay in the DB but are no longer used for pairing.

## 3. What recent winning combinations say (Ultra 6/58, 1,659 draws)

- Hot 10 of the last 30 draws → next draw: 1.033 hits vs 1.034 random (rolling, 1,559 tests).
- Numbers repeated from the previous draw: 0.621 vs 0.621 random. Last 30 draws: 0.87 (a streak
  that does not persist across the history).
- Last 30 draws: frequencies pass uniformity (χ² 53.3, df 57); sums ran high (mean 188 vs 176,
  z 1.6, not significant). Most frequent in the last 30: 14 (8×), 54 (7×).
- So the models should not chase recent numbers. They should give well-shaped, varied tickets.
  That is what the models are scored on.

## 4. Backtest (current code, 20 draws per game, means over 5 games)

| Model | error | random | rand≤ | sum z | repeat | echo (vs 0.73 random) |
|---|---|---|---|---|---|---|
| AnomalyDetection | 20.25 | 23.88 | 0.041 | −0.00 | 0.00 | 0.67 |
| XGBoost | 20.79 | 23.88 | 0.079 | −0.01 | 0.00 | 0.61 |
| DecisionTree | 23.04 | 23.88 | 0.431 | −0.13 | 0.00 | 0.57 |
| MarkovChain | 23.72 | 23.88 | 0.489 | −0.22 | 0.00 | 0.77 |
| NashHotFilter | 24.18 | 23.88 | 0.544 | −0.20 | 0.07 | 0.74 |
| DRL | 25.66 | 23.88 | 0.704 | −0.33 | 0.06 | 0.73 |

No model code changed in this run (XGBoost was changed this morning; one change per model per week).

## 5. Tests and deploy

- Unit: **99 passed** (89 + 10 new draw-timing tests).
- E2E `api.spec` on the no-traffic candidate: **8/8**. Extra dry-run Ultra 6/58: target 2026-12-04,
  7 models valid, nothing written. `site.spec` on bayanwin.net after traffic moved: **1/1**.
- Commit **1e7589b** on `main`. Image `gcr.io/bayanwin-494212/lof-backend:1e7589b`.
- Cloud Run **lof-backend-00023-noz** at 100%. Rollback:
  `gcloud run services update-traffic lof-backend --project bayanwin-494212 --region asia-southeast1 --to-revisions lof-backend-00021-raj=100`.

## 6. Next week (adds to this morning's queue)

1. Judge MarkovChain, DRL, XGBoost with the corrected pairing (≥ 8 scored tickets each).
2. DRL: worst on the backtest (rand≤ 0.70, sum z −0.33). First candidate to change next week.
3. Old accuracy rows made from after-draw tickets still feed DRL/Miro history; consider ignoring
   rows whose prediction was made after its draw (needs created_at on the accuracy read path).
4. This morning's queue items 2–8 unchanged (stats dedupe, duplicate rows in DB, Miro context, …).
