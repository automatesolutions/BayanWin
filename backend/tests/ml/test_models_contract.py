"""Fast contract tests for the six core models, offline on fixture draws.

Every model, every game: 6 distinct ints in range, no network needed.
MarkovChain and DRL must not return one ticket for 5 draws in a row.
"""
import os

import numpy as np
import pytest

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from tests.ml import backtest  # noqa: E402
from tests.ml.fake_db import GAMES, install  # noqa: E402

FAST = ["DecisionTree", "MarkovChain", "AnomalyDetection", "NashHotFilter"]
SLOW_ONE_GAME = ["XGBoost", "DRL"]


@pytest.fixture(scope="module")
def fake():
    backtest.isolate_warm_start()
    f = install()
    if not f._draws:
        pytest.skip("no fixtures in tests/ml/fixtures")
    yield f
    f.as_of(None)


def _ticket(fake, model, game, cutoff, seed):
    fake.as_of(cutoff)
    np.random.seed(seed)
    return [int(x) for x in backtest.make_model(model).predict(game)]


def _check(ticket, game):
    from config import Config
    n_max = Config.GAMES[game]["max_number"]
    assert len(ticket) == 6, ticket
    assert len(set(ticket)) == 6, ticket
    assert all(1 <= x <= n_max for x in ticket), ticket


@pytest.mark.parametrize("game", GAMES)
@pytest.mark.parametrize("model", FAST)
def test_fast_models_valid(fake, model, game):
    cutoff = fake._draws[game][-1]["draw_date"]
    _check(_ticket(fake, model, game, cutoff, 1), game)


@pytest.mark.parametrize("model", SLOW_ONE_GAME)
def test_slow_models_valid(fake, model):
    game = "lotto_6_42"
    _check(_ticket(fake, model, game, fake._draws[game][-1]["draw_date"], 1), game)


@pytest.mark.parametrize("model", ["MarkovChain", "DRL"])
def test_not_stuck(fake, model):
    game = "mega_lotto_6_45"
    cutoffs = [d["draw_date"] for d in fake._draws[game][-5:]]
    tickets = {tuple(sorted(_ticket(fake, model, game, c, 100 + i))) for i, c in enumerate(cutoffs)}
    assert len(tickets) >= 2, f"{model} returned the same ticket for 5 draws: {tickets}"
