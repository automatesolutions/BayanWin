"""Which draw a prediction is for, by clock time (PCSO draws at 9:00 PM Manila).

Before 2026-12-02 a prediction's target_draw_date was the server's UTC calendar day.
A ticket made at 01:19 Manila on Dec 2 (after the Dec 1 draw) was labelled "2026-12-01",
and a model trained on the Dec 1 result could look like it "predicted" Dec 1.
Here a prediction always belongs to the first draw that happens after it was made.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, List, Optional, Sequence
from zoneinfo import ZoneInfo

MANILA = ZoneInfo("Asia/Manila")
DRAW_HOUR = 21  # 9:00 PM Manila, same as jev.toml [draws] hour


def draw_instant(day: date, hour: int = DRAW_HOUR) -> datetime:
    return datetime.combine(day, time(hour), tzinfo=MANILA)


def parse_created_at(value) -> Optional[datetime]:
    """created_at as an aware UTC datetime. Naive strings are UTC (Cloud Run's clock)."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def first_draw_after_instant(
    made_at: datetime, draw_dates_sorted: Sequence[date], max_days: int = 7, hour: int = DRAW_HOUR
) -> Optional[date]:
    """The first draw date whose 9 PM Manila draw is strictly after made_at."""
    local_day = made_at.astimezone(MANILA).date()
    i = bisect_left(draw_dates_sorted, local_day)
    while i < len(draw_dates_sorted) and draw_instant(draw_dates_sorted[i], hour) <= made_at:
        i += 1
    if i < len(draw_dates_sorted) and (draw_dates_sorted[i] - local_day).days <= max_days:
        return draw_dates_sorted[i]
    return None


def scored_draw_for(
    created_at, fallback_date: Optional[date], draw_dates_sorted: Sequence[date], max_days: int = 7
) -> Optional[date]:
    """The one draw a prediction is scored against.

    By created_at when present (all rows written by the app have it). Without it, the old
    rule: the first draw strictly after the stored date.
    """
    made_at = parse_created_at(created_at)
    if made_at is not None:
        return first_draw_after_instant(made_at, draw_dates_sorted, max_days)
    if fallback_date is None:
        return None
    i = bisect_right(draw_dates_sorted, fallback_date)
    if i < len(draw_dates_sorted) and (draw_dates_sorted[i] - fallback_date).days <= max_days:
        return draw_dates_sorted[i]
    return None


def next_draw_date(draw_weekdays: Iterable[int], now: Optional[datetime] = None, hour: int = DRAW_HOUR) -> date:
    """Date of the next scheduled draw strictly after now (Manila time)."""
    days = set(draw_weekdays)
    now = (now or datetime.now(timezone.utc)).astimezone(MANILA)
    for ahead in range(0, 15):
        day = (now + timedelta(days=ahead)).date()
        if day.weekday() in days and draw_instant(day, hour) > now:
            return day
    return now.date()
