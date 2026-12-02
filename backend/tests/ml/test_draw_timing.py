"""A prediction belongs to the first 9 PM Manila draw after it was made (2026-12-02 fix).

Real case: Ultra 6/58 tickets made 2026-12-01 17:19 UTC (01:19 Manila, Dec 2) were stored
as target "2026-12-01", after the Dec 1 draw. They must be scored against Dec 4.
"""
from datetime import date, datetime, timezone

from utils.draw_timing import next_draw_date, parse_created_at, scored_draw_for

ULTRA_DAYS = (1, 4, 6)  # Tue, Fri, Sun
DRAWS = [date(2026, 11, 29), date(2026, 12, 1), date(2026, 12, 4)]


def owner(created_at, fallback=None):
    return scored_draw_for(created_at, fallback, DRAWS)


def test_after_the_draw_goes_to_the_next_draw():
    assert owner("2026-12-01T17:19:49.123456") == date(2026, 12, 4)


def test_evening_before_draw_day():
    assert owner("2026-11-30T11:01:01") == date(2026, 12, 1)  # 19:01 Manila Nov 30


def test_draw_day_morning_counts_for_that_nights_draw():
    assert owner("2026-12-01T02:00:00") == date(2026, 12, 1)  # 10:00 Manila


def test_cutoff_is_9pm_manila():
    assert owner("2026-12-01T12:59:59") == date(2026, 12, 1)  # 20:59:59 Manila
    assert owner("2026-12-01T13:00:00") == date(2026, 12, 4)  # 21:00 Manila: draw has started


def test_offsets_and_z_are_respected():
    assert owner("2026-12-01T20:59:00+08:00") == date(2026, 12, 1)
    assert owner("2026-12-01T13:30:00Z") == date(2026, 12, 4)


def test_no_later_draw_yet():
    assert owner("2026-12-04T14:00:00") is None


def test_missing_created_at_uses_old_rule():
    assert owner(None, date(2026, 11, 30)) == date(2026, 12, 1)
    assert owner("not a date", date(2026, 12, 1)) == date(2026, 12, 4)


def test_parse_naive_is_utc():
    assert parse_created_at("2026-12-01T17:19:49").tzinfo == timezone.utc


def test_next_draw_date_for_new_predictions():
    utc = timezone.utc
    assert next_draw_date(ULTRA_DAYS, datetime(2026, 12, 1, 2, 0, tzinfo=utc)) == date(2026, 12, 1)
    assert next_draw_date(ULTRA_DAYS, datetime(2026, 12, 1, 13, 0, tzinfo=utc)) == date(2026, 12, 4)
    assert next_draw_date(ULTRA_DAYS, datetime(2026, 12, 1, 17, 19, tzinfo=utc)) == date(2026, 12, 4)
    # Sunday 22:00 Manila -> Tuesday
    assert next_draw_date(ULTRA_DAYS, datetime(2026, 12, 6, 14, 0, tzinfo=utc)) == date(2026, 12, 8)


def test_pipeline_target_is_a_draw_day():
    import pytest
    app_module = pytest.importorskip("app")
    for game, days in {"ultra_lotto_6_58": ULTRA_DAYS}.items():
        d = app_module._next_draw_date_for(game)
        assert d.weekday() in days
