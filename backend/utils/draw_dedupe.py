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


# Most raw rows any reader asks InstantDB for (the same cap the models use).
MAX_RAW_ROWS = 10000


def get_unique_results(game_type: str, limit: int, order_by: str = "draw_date.desc") -> List[Dict]:
    """Read draws for stats pages: up to `limit` distinct draws, duplicates dropped.

    Reads min(limit * OVERFETCH, MAX_RAW_ROWS) raw rows, like get_historical_data, so the
    stats pages count the same draws the models train on.
    """
    from services.instantdb_client import instantdb

    fetch = min(max(limit, 1) * OVERFETCH, MAX_RAW_ROWS)
    rows = dedupe_draws(instantdb.get_results(game_type, limit=fetch, offset=0, order_by=order_by))
    return rows[:limit]
