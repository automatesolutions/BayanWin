"""Repeated copies of one draw must count once in what the models read."""
from tests.ml.fake_db import install
from utils.draw_dedupe import dedupe_draws


def _row(i, date, nums):
    r = {"id": f"r{i}", "draw_date": date}
    r.update({f"number_{k + 1}": n for k, n in enumerate(nums)})
    return r


def test_dedupe_keeps_first_copy_only():
    rows = [_row(1, "2026-09-04", [5, 9, 12, 34, 47, 53]),
            _row(2, "2026-09-04T00:00:00", [53, 47, 34, 12, 9, 5]),
            _row(3, "2026-09-02", [1, 2, 3, 4, 5, 6]),
            _row(4, "2026-09-04", [1, 2, 3, 4, 5, 6])]
    out = dedupe_draws(rows)
    assert [r["id"] for r in out] == ["r1", "r3", "r4"]


def test_historical_data_and_frequency_ignore_copies(monkeypatch):
    fake = install()
    g = "lotto_6_42"
    real = fake.get_results

    def with_copies(game_type, limit=50, offset=0, order_by="draw_date.desc"):
        rows = real(game_type, limit=limit, offset=offset, order_by=order_by)
        doubled = []
        for r in rows:
            doubled += [r, dict(r, id=r["id"] + "-copy")]
        return doubled[:limit]

    from utils.data_processor import get_historical_data
    from utils.frequency_analysis import calculate_frequency
    clean_df = get_historical_data(g, limit=50)
    clean_freq = calculate_frequency(g)
    from services import instantdb_client
    monkeypatch.setattr(instantdb_client.instantdb, "get_results", with_copies)
    df = get_historical_data(g, limit=50)
    assert len(df) == 50
    assert list(df["draw_date"]) == list(clean_df["draw_date"])
    assert calculate_frequency(g) == clean_freq
