"""Miro's final ticket is its own: limited overlap with any base pick and few hottest numbers."""
import random

from tests.ml.fake_db import install
from services import miro_strategy as ms

G = "ultra_lotto_6_58"


def _preds(rng, n=58):
    return {m: {"numbers": sorted(rng.sample(range(1, n + 1), 6))} for m in ms.BASE_MODEL_ORDER}


def _check(ticket, preds, hot):
    assert len(ticket) == 6 and len(set(ticket)) == 6
    assert all(1 <= x <= 58 for x in ticket)
    for p in preds.values():
        assert len(set(ticket) & set(p["numbers"])) <= ms.MIRO_MAX_SHARED_WITH_ONE_MODEL
    assert sum(x in hot for x in ticket) <= ms.MIRO_MAX_FROM_HOT_TOP


def test_exact_copy_of_a_base_pick_is_changed():
    rng = random.Random(1)
    hot = [22, 14, 43, 5, 10]
    for _ in range(200):
        preds = _preds(rng)
        copy = list(preds["XGBoost"]["numbers"])
        out = ms.diversify_ticket(copy, preds, G, hot_top=hot, rng=rng)
        _check(out, preds, hot)


def test_hottest_numbers_are_capped_and_sum_barely_moves():
    rng = random.Random(2)
    hot = [22, 14, 43, 5, 10]
    preds = {m: {"numbers": [1, 2, 3, 4, 6, 7]} for m in ms.BASE_MODEL_ORDER}
    out = ms.diversify_ticket([14, 22, 30, 43, 50, 55], preds, G, hot_top=hot, rng=rng)
    _check(out, preds, hot)
    assert abs(sum(out) - (14 + 22 + 30 + 43 + 50 + 55)) <= 20


def test_ticket_already_fine_is_unchanged():
    preds = {m: {"numbers": [1, 2, 3, 4, 6, 7]} for m in ms.BASE_MODEL_ORDER}
    assert ms.diversify_ticket([9, 18, 27, 36, 45, 54], preds, G, hot_top=[22, 14]) == [9, 18, 27, 36, 45, 54]


def test_vote_fallback_follows_the_rules():
    install()
    rng = random.Random(3)
    hot = ms._hot_top(G)
    for _ in range(30):
        preds = _preds(rng)
        _check(ms.deterministic_fallback_votes(preds, G), preds, hot)


def test_carry_over_fact_is_near_random():
    install()
    co = ms.hot_carry_over(G)
    assert co["draws_checked"] == ms.CARRY_OVER_DRAWS
    assert abs(co["hot10_mean_hits_next_draw"] - co["random_10_numbers_mean_hits"]) < 0.3
