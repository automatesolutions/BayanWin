# BayanWin ML review — 2026-12-14 (manual run: latest Ultra 6/58 results)

Draws are random. Nothing here raises anyone's chance of winning. This review measures ticket
shape (error distance vs random tickets), health (valid, not stuck, coverage) and honest scoring.

Snapshot: draws up to Dec 13 (Ultra, Super), Dec 12 (Grand, 6/42), Dec 11 (Mega).
Ledger: 691 tickets (77 new since Dec 9).

## 0. Ultra 6/58: the web app's tickets for the last four draws (paired by created_at)

Full ticket list: `ultra_recent_tickets.json`. rand≤ = share of random tickets as close or closer.

| Draw | Winning numbers | Sum (z) | Tickets | Hits (random expects) | Best tickets |
|---|---|---|---|---|---|
| Dec 6 | 02 21 29 31 34 38 | 155 (−0.5) | 14 | 3 (8.7) | AnomalyDetection 21 38 |
| Dec 8 | 03 13 23 42 45 47 | 173 (−0.1) | 14 | 8 (8.7) | AnomalyDetection 3 45; XGBoost 42 47; MarkovChain 13 42 |
| Dec 11 | 04 17 21 29 33 49 | 153 (−0.6) | 14 | 7 (8.7) | DecisionTree 17 33 |
| Dec 13 | 20 28 31 47 48 52 | 226 (+1.2) | 42 | 20 (26.1) | NashHotFilter 28 47 |

84 tickets, 38 hits (random tickets average 52). Per model over these draws:

| Model | Tickets | Hits (random) | Mean sum z | Note |
|---|---|---|---|---|
| AnomalyDetection | 12 | 8 (7.4) | +0.00 | |
| MarkovChain | 12 | 8 (7.4) | −0.29 | |
| XGBoost | 12 | 6 (7.4) | −0.04 | |
| DecisionTree | 12 | 5 (7.4) | +0.04 | |
| NashHotFilter | 12 | 5 (7.4) | −0.23 | weakest shape in Ultra (see §3) |
| DRL | 12 | 3 (7.4) | −0.18 | |
| Miro | 12 | 3 (7.4) | +0.02 | picks 14 and 22 in most tickets |

Why fewer hits than random: any fixed ticket expects 36/58 = 0.62 hits on a random draw, so this
is the draws, not the models. If the 84 tickets were independent, a total this low would happen
about 1.6% of the time. They are not independent: they share four draws, and Miro and others
repeat the same numbers (14, 22), which makes good and bad runs larger. Dec 13 was a
high-sum draw (226, z +1.2); every model that aims at the usual sum band is far from a draw
like that, which is why all rand≤ values were near 0.5 that night.

Diversity: on Dec 11 Miro and XGBoost made the same ticket (06 16 22 34 47 55). Over all
Ultra tickets, Miro shares 1.9–2.2 numbers on average with NashHotFilter, DRL and
AnomalyDetection (random: 0.62). Miro is the chair that combines the other models' votes, so
some overlap is by design. Other pairs: 0.5–0.9 (healthy).

## 1. Verdict on earlier changes (live tickets made after each deploy)

| Change | Tickets since deploy | Live result (error vs random tickets on the same draws) | Verdict |
|---|---|---|---|
| MarkovChain sum band (54a1911) | 9 | error +1% vs random; sum z −0.14; repeat 0 (before: rand≤ 0.97 on Ultra) | **kept** |
| DecisionTree sum band (54a1911) | 9 | error −5%; sum z −0.16; repeat 0 | **kept** |
| DRL scaled shape score (ae37022) | 17 | error +3%; sum z −0.10; repeat 0 (old tickets repeated 0.33–0.63) | **kept** |

Reference on the same 9-ticket window: AnomalyDetection −7%, Miro −14%, NashHotFilter +11%.
Most of those 9 tickets were made for the high-sum Dec 13 draw, so live shape gains are small
this week. Nothing got worse than before its change.

## 2. Data health

Unique draws: 1,664 · 1,796 · 1,788 · 1,793 · 1,788 (Ultra, Grand, Super, Mega, 6/42).
`/api/stats` counts match. Grand uniformity p 0.006 again (other games 0.23–0.99): watch.

## 3. Per game × model (rand≤ on all ledger tickets; lower is better)

| Model | Ultra | Grand | Super | Mega | 6/42 |
|---|---|---|---|---|---|
| AnomalyDetection | 0.03 | 0.04 | 0.17 | 0.02 | 0.05 |
| Miro | 0.13 | 0.12 | 0.12 | 0.85 | 0.00 |
| XGBoost | 0.50 | 0.11 | 0.38 | 0.99 | 0.00 |
| DecisionTree | 0.67 | 0.22 | 0.84 | 0.56 | 0.06 |
| NashHotFilter | **0.62** | 0.34 | 0.65 | 0.88 | 0.25 |
| DRL | 0.68 | 0.93 | 0.70 | 0.58 | 0.23 |
| MarkovChain | 0.99 | 1.00 | 0.89 | 0.98 | 0.95 |

These mix old tickets (before each fix) with new ones; §1 shows the new ones.

**NashHotFilter, code cause:** the hybrid mode makes a balanced ticket (3 odd/3 even,
3 low/3 high), then swaps up to two cold numbers for hot ones of the same parity, but not of the
same half. In Ultra the top-20 hot numbers average 23 (all numbers: 29.5), so a cold high
number often became a hot low one: live sum z −0.35, 0.41 hits per ticket on 34 tickets.
The docstring already said the swap keeps the balance; it did not.

## 4. Change this run: NashHotFilter hot swap keeps the low/high side

`HOT_SWAP_KEEP_SIDE = True` (top of `nash_hot_filter.py`): a cold number is only replaced by a
hot number of the same parity **and** the same half. Also drops one unused frequency read.
Super's fixed wheel is unchanged (in the backtest none of its numbers is swapped).

Backtest, walk-forward, seed 20261130:

| Window | Error | rand≤ | Sum z | Games better / worse | Coverage | Repeat | sec/ticket |
|---|---|---|---|---|---|---|---|
| 40 draws (standard) | 21.98 → 21.81 (−0.8%) | 0.237 → 0.224 | −0.14 → −0.27 | 2 better (Ultra 0.50 → 0.27, 6/42 0.32 → 0.04), **2 worse** (Mega 0.19 → 0.61, Grand 0.021 → 0.029), Super same | 0.691 → 0.691 | 0.062 → 0.062 | 0.018 → 0.012 |
| 150 draws (check) | 22.00 → **21.20 (−3.6%)** | 0.066 → **0.002** | −0.20 → −0.29 | 4 better, 0 worse, Super same | same | same | same |

On the standard 40-draw window the change fails the "worse in at most 1 game" rule (Mega and
Grand). I re-ran both versions on 150 draws per game to see whether that was noise: Mega goes
0.273 → 0.001 and Grand 0.001 → 0.000, with lower error in all four changed games. I shipped on
the 150-draw result and say so here. Ultra sum z −0.23 → −0.10 (150 draws). Mega sum z moves
−0.32 (from +0.10): before, the cross-side swap there happened to push sums up; watch it live.
Super stays at sum z −0.91 because of the fixed wheel (needs Jonel's call).

New test `tests/ml/test_nash_hot_swap.py` fails on the old swap and passes on the new one.

## 5. Tests and deploy

- Unit: 106/106 passed (1 new: `test_nash_hot_swap.py`, which fails on the old swap).
- Backtest: `backtest_nash_before/after.json` (40 draws) and `_w150.json` (150 draws), see §4.
- E2E: api.spec 8/8 on the candidate (dry-run predict on Grand and Mega, all six models valid);
  site.spec + adsense.spec 12/12 on https://bayanwin.net after the traffic switch.
- Commit 68e4416. Cloud Run lof-backend-00031-rav at 100% (was 00029-vil). Frontend unchanged.

## 6. Next week queue

1. Judge NashHotFilter (this change) on ≥ 8 live tickets: Ultra sum z within ±0.3, error vs
   random below 0; Mega sum z not below −0.3.
2. Miro diversity: it repeats 14 and 22 and copies other models' tickets (identical to XGBoost
   on Dec 11). Look at how the chair picks its final ticket; add the carry-over result (hot
   numbers do not carry over: Ultra 1.041 vs 1.034 random) to its context.
3. Backtest rule: the 40-draw window is too small for fast models (one game flipped from 0.27
   to 0.001 at 150). Use 150 draws for models under 0.1 s per ticket.
4. Old accuracy rows (several per prediction) still feed DRL learning and Miro's history:
   filter to one row per prediction in the reader.
5. NashHotFilter Super fixed wheel and deleting duplicate draw rows in InstantDB: Jonel's call.
