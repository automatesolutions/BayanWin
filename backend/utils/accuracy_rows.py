"""One accuracy row per prediction, scored against that prediction's own draw.

Before 2026-11-30 the accuracy job scored each prediction against every draw near its date,
so the table still holds 2-6 rows for most older predictions (2026-12-16: 82-97% of the
newest 1,000 rows per game). Since then new predictions get one row, but the old rows were
never removed, and DRL's learning and Miro's "historical error by model" read them all:
a pick was judged partly on draws it was never made for.

This filter keeps, for each prediction, only the row whose result is the first draw after
the prediction was made (the same rule the accuracy job uses now, utils.draw_timing).
Rows it cannot pair that way are dropped. Nothing is deleted from the database.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Dict, Iterable, List, Optional

from utils.draw_timing import scored_draw_for


def _day(value) -> Optional[date]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def own_draw_rows(accuracy: Iterable[Dict], predictions: Iterable[Dict], results: Iterable[Dict]) -> List[Dict]:
    """Accuracy rows filtered to one per prediction, against its own draw. Order is kept."""
    result_day: Dict[str, date] = {}
    for r in results:
        d = _day(r.get("draw_date"))
        if r.get("id") and d:
            result_day[str(r["id"])] = d
    draw_days = sorted(set(result_day.values()))

    owner: Dict[str, Optional[date]] = {}
    for p in predictions:
        pid = p.get("id")
        if not pid:
            continue
        owner[str(pid)] = scored_draw_for(
            p.get("created_at"), _day(p.get("target_draw_date")), draw_days
        )

    kept: List[Dict] = []
    seen = set()
    for row in accuracy:
        pid = str(row.get("prediction_id", ""))
        if pid in seen or pid not in owner:
            continue
        target = owner[pid]
        if target is not None and result_day.get(str(row.get("result_id", ""))) == target:
            kept.append(row)
            seen.add(pid)
    return kept
