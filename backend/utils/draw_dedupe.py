"""Drop repeated copies of the same draw.

Production InstantDB holds some draws several times (same date, same six numbers,
different row ids; up to 9 copies in Ultra 6/58, none newer than 2026-09). Models that
count every row weigh those old draws several times over. This keeps the first row of
each (draw date, sorted numbers) pair. It reads only; nothing in the database changes.
"""
from typing import Dict, List

# Max copies seen of one draw on 2026-12-02 was 9; reads ask for this many times more
# rows so a limited read still returns `limit` distinct draws.
OVERFETCH = 10


def draw_key(row: Dict):
    nums = tuple(sorted(row.get(f"number_{k}") for k in range(1, 7) if row.get(f"number_{k}") is not None))
    return (str(row.get("draw_date"))[:10], nums)


def dedupe_draws(rows: List[Dict]) -> List[Dict]:
    seen = set()
    out = []
    for r in rows or []:
        k = draw_key(r)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out
