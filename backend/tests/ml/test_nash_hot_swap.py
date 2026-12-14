"""NashHotFilter's hot swap keeps each replaced number's parity and low/high half."""
import numpy as np
from tests.ml.fake_db import install
from ml_models import nash_hot_filter as nhf
from config import Config


def test_hot_swap_keeps_parity_and_side(monkeypatch):
    install()
    g = "ultra_lotto_6_58"
    mid = Config.GAMES[g]["max_number"] // 2
    cold = [n for n, _ in nhf.get_cold_numbers(g, bottom_n=15)]
    # A ticket made of cold numbers, so the filter has something to swap.
    ticket = sorted(cold[:6])
    np.random.seed(1)
    for _ in range(30):
        out = nhf._apply_hot_filter_to_ticket(ticket, g, replace_count=2)
        assert len(set(out)) == 6
        assert sum(n % 2 for n in out) == sum(n % 2 for n in ticket)
        assert sum(n <= mid for n in out) == sum(n <= mid for n in ticket)
