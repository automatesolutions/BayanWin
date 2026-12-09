"""MarkovChain and DecisionTree keep ticket sums in the middle band of real draws (2026-12-09).

Shape calibration only: these tests check the sum filter works, not that it wins.
"""
import os

import numpy as np
import pytest

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from tests.ml import backtest  # noqa: E402
from tests.ml.fake_db import install  # noqa: E402

GAME = "lotto_6_42"


@pytest.fixture(scope="module")
def fake():
    backtest.isolate_warm_start()
    f = install()
    if GAME not in f._draws:
        pytest.skip("no fixtures in tests/ml/fixtures")
    yield f
    f.as_of(None)


@pytest.mark.parametrize("model", ["MarkovChain", "DecisionTree"])
def test_ticket_sums_in_band(fake, model):
    draws = fake._draws[GAME]
    inside = 0
    for i, tgt in enumerate(draws[-5:]):
        fake.as_of(tgt["draw_date"])
        np.random.seed(100 + i)
        m = backtest.make_model(model)
        t = [int(x) for x in m.predict(GAME)]
        band = m.sum_band if model == "MarkovChain" else m.pick_sum_band
        assert band is not None and band[0] < band[1]
        inside += band[0] <= sum(t) <= band[1]
    fake.as_of(None)
    assert inside >= 4, f"{model}: only {inside}/5 tickets inside the sum band"


def test_markov_band_off_returns_none():
    from ml_models.markov_chain import MarkovChainModel
    m = MarkovChainModel()
    assert m._sample_in_sum_band((5, 5, 5, 5, 5), (1, 1, 1, 1, 1)) is None  # untrained: no band
