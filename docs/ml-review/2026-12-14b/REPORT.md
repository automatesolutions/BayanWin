# BayanWin ML review — 2026-12-14b (Miro diversity, asked for by Jonel)

Draws are random. Nothing here raises anyone's chance of winning. Follows `2026-12-14/REPORT.md`.

## Problem

Production logs: the LLM chairman produced a valid ticket in 42 of 42 runs (the vote fallback
never ran), so what Miro shows is what the chairman picks. In the ledger (69 runs where Miro and
the base models ran together):

- In 48 runs all six of Miro's numbers came from the base models' tickets.
- In 33 runs it shared 4 or more numbers with one base ticket; 3 were exact copies
  (Dec 11 Ultra: identical to XGBoost, 06 16 22 34 47 55).
- Ultra: 22 in 18 of 32 tickets, 14 in 17, 43 in 15 (the three hottest numbers; a random
  number appears in about 10%). Super: 19, 30, 3, 29, 41, 13, the numbers of NashHotFilter's
  fixed wheel.
- Hot numbers do not carry over (Ultra hot-10 1.041 hits vs 1.034 random), so this only made
  Miro repeat the others.

Code cause: `build_miro_context` gives the chairman the base picks and the hot list, and its
prompt says "respect hot/cold"; nothing told it the carry-over result or limited copying.

## Change (`services/miro_strategy.py`)

1. **Guard in code** `diversify_ticket`, applied to every Miro ticket (chairman, repair pass and
   vote fallback): at most 3 numbers shared with any one base pick
   (`MIRO_MAX_SHARED_WITH_ONE_MODEL`) and at most 1 of the 5 hottest numbers
   (`MIRO_MAX_FROM_HOT_TOP`). A removed number is replaced by one of the 5 nearest numbers that
   break no rule, so the ticket sum barely moves; which hot number is dropped is random, so no
   single number becomes a fixture.
2. **Context**: new `hot_number_carry_over` (measured on the last 200 draws, every run) and
   `diversity_rules`; the chairman prompt states both and no longer says to respect hot/cold.
3. **Vote fallback**: ties are broken at random (they were broken by the smallest number, which
   made fallback tickets run low).

## Check (replay of the 69 past live Miro tickets through the guard)

The chairman's LLM call cannot be backtested, so I replayed its real tickets through the guard:

| | Before | After |
|---|---|---|
| Tickets changed | — | 62 of 69 |
| Most numbers shared with one base pick (mean) | 3.59 | 2.80 |
| Shares 4+ with one base pick | 33 runs | 0* |
| Top-5 hot numbers per ticket | 2.38 | 0.93 |
| Sum z | +0.10 | +0.05 |
| Error vs the paired draw (67 scored) | 22.83 | 22.66 |
| Ultra most-used number | 22 in 18/32 | 5 in 9/23 |

*One replay row still showed 5: an artifact of grouping two runs from the same 5 minutes; with
that run's own base picks the guard brings it to 3.

Hits 51 → 46 on those 67 tickets: noise (any ticket expects 36/N), not a reason either way.

## Tests and deploy

- Unit: 111/111 passed (5 new in `tests/ml/test_miro_diversity.py`).
- E2E: api.spec 8/8 on the candidate; a dry-run Ultra predict on the candidate gave Miro (vote
  path) at most 3 numbers shared with any model. The LLM path only runs on real predictions,
  which this skill never makes; the guard is the same function for both paths.
- site.spec + adsense.spec 12/12 on https://bayanwin.net after the switch.
- Commit 1306c71. Cloud Run lof-backend-00033-lah at 100% (was 00031-rav).

## Next

Judge on ≥ 8 live Miro tickets: max shared with one base pick ≤ 3 in every run, hottest-5 per
ticket ≤ 1, Miro pair overlap with each model near random (0.62 in Ultra), sum z within ±0.3.
