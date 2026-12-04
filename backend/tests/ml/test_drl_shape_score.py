"""DRL final pick: the sum check is scaled to 0..1 so it can move the choice (2026-12-04)."""
import pytest

drl = pytest.importorskip("ml_models.drl_agent")


def test_shape_score_scaled_to_one():
    agent = drl.DRLAgent.__new__(drl.DRLAgent)
    hist = {150: 0.010, 170: 0.020, 230: 0.002}
    assert agent._mc_validation_score([20, 25, 30, 30, 30, 35], hist) == pytest.approx(1.0)   # sum 170, the peak
    assert agent._mc_validation_score([1, 2, 3, 4, 5, 135], hist) == pytest.approx(0.5)      # sum 150
    assert agent._mc_validation_score([1, 2, 3, 4, 5, 6], hist) == 0                         # sum outside


def test_unscaled_flag_keeps_old_behaviour(monkeypatch):
    monkeypatch.setattr(drl, "SHAPE_SCORE_SCALED", False)
    agent = drl.DRLAgent.__new__(drl.DRLAgent)
    assert agent._mc_validation_score([20, 25, 30, 30, 30, 35], {170: 0.02}) == pytest.approx(0.02)
