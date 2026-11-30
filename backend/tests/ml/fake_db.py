"""Offline stand-in for services.instantdb_client.instantdb, used by the ML tests.

Serves draw results from tests/ml/fixtures/results_<game>.json (a copy of the live
/api/results pages, refreshed by the weekly ML review). `as_of(date)` hides every draw
on or after `date`, so a model only sees the past when it predicts that draw.

install() patches the read methods on the real singleton, so every module that did
`from services.instantdb_client import instantdb` sees the fixtures. Writes raise, so a
test can never touch production.
"""
import json
import os
from typing import Dict, List, Optional

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
GAMES = ["ultra_lotto_6_58", "grand_lotto_6_55", "super_lotto_6_49", "mega_lotto_6_45", "lotto_6_42"]


def load_draws(game_type: str) -> List[Dict]:
    """Fixture draws, oldest first, in the InstantDB row shape (number_1..number_6)."""
    with open(os.path.join(FIXTURES, f"results_{game_type}.json"), encoding="utf-8") as f:
        rows = json.load(f)
    out = []
    for i, r in enumerate(rows):
        nums = r.get("numbers") or [r.get(f"number_{k}") for k in range(1, 7)]
        if not nums or len(nums) != 6 or any(n is None for n in nums):
            continue
        nums = sorted(int(n) for n in nums)
        row = {"id": r.get("id") or f"{game_type}-{i}", "draw_date": str(r["draw_date"])[:10],
               "draw_number": r.get("draw_number"), "jackpot": r.get("jackpot"), "winners": r.get("winners")}
        row.update({f"number_{k + 1}": n for k, n in enumerate(nums)})
        out.append(row)
    out.sort(key=lambda r: r["draw_date"])
    return out


class FakeInstantDB:
    def __init__(self):
        self._draws = {g: load_draws(g) for g in GAMES if os.path.exists(os.path.join(FIXTURES, f"results_{g}.json"))}
        self._cutoff: Optional[str] = None

    def as_of(self, date: Optional[str]) -> None:
        """Only draws strictly before `date` (YYYY-MM-DD) are visible. None = all."""
        self._cutoff = date

    def draws(self, game_type: str) -> List[Dict]:
        rows = self._draws.get(game_type, [])
        if self._cutoff:
            rows = [r for r in rows if r["draw_date"] < self._cutoff]
        return rows

    def get_results_with_total(self, game_type: str, limit: int = 50, offset: int = 0,
                               order_by: str = "draw_date.desc"):
        rows = self.draws(game_type)
        if order_by.endswith("desc"):
            rows = rows[::-1]
        page = [dict(r) for r in rows[offset:offset + (limit or len(rows))]]
        return page, len(rows), offset + len(page) < len(rows)

    def get_results(self, game_type: str, limit: int = 50, offset: int = 0,
                    order_by: str = "draw_date.desc") -> List[Dict]:
        return self.get_results_with_total(game_type, limit, offset, order_by)[0]

    def get_predictions(self, game_type: str, limit: int = 50, offset: int = 0) -> List[Dict]:
        return []

    def get_prediction_accuracy(self, game_type: str, prediction_id: Optional[str] = None) -> List[Dict]:
        return []

    def _no_writes(self, *a, **k):
        raise RuntimeError("FakeInstantDB: writes are not allowed in ML tests")


def install() -> FakeInstantDB:
    """Patch the real singleton's methods in place and return the fake."""
    from services import instantdb_client
    fake = FakeInstantDB()
    real = instantdb_client.instantdb
    for name in ("get_results", "get_results_with_total", "get_predictions", "get_prediction_accuracy"):
        setattr(real, name, getattr(fake, name))
    for name in ("create_result", "create_prediction", "create_prediction_accuracy", "upsert_sheet_cursor"):
        setattr(real, name, fake._no_writes)
    return fake
