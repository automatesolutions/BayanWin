"""Each prediction is scored once, against the first draw after it."""
from datetime import date

import pytest

app_module = pytest.importorskip("app")


def test_first_draw_after_picks_next_draw_only():
    draws = [date(2026, 11, 24), date(2026, 11, 26), date(2026, 11, 28)]
    f = app_module.first_draw_after
    assert f(date(2026, 11, 23), draws) == date(2026, 11, 24)
    assert f(date(2026, 11, 24), draws) == date(2026, 11, 26)  # same-day pick scores the next draw
    assert f(date(2026, 11, 25), draws) == date(2026, 11, 26)
    assert f(date(2026, 11, 28), draws) is None                # no later draw yet
    assert f(date(2026, 11, 10), draws) is None                # more than 7 days


def test_one_draw_per_prediction():
    draws = [date(2026, 11, d) for d in (17, 19, 21, 24, 26, 28)]
    preds = [date(2026, 11, d) for d in range(15, 29)]
    targets = [app_module.first_draw_after(p, draws) for p in preds]
    assert all(t is None or t > p for p, t in zip(preds, targets))
