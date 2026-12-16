"""DRL and Miro read one accuracy row per prediction: the one for the draw it was made for."""
from utils.accuracy_rows import own_draw_rows

RESULTS = [
    {"id": "r10", "draw_date": "2026-12-10T00:00:00"},
    {"id": "r12", "draw_date": "2026-12-12T00:00:00"},
    {"id": "r12b", "draw_date": "2026-12-12T00:00:00"},  # duplicate row of the same draw
    {"id": "r15", "draw_date": "2026-12-15T00:00:00"},
]


def test_keeps_only_the_own_draw_row():
    # made 11 Dec 10:00 UTC (18:00 Manila): its draw is 12 Dec
    preds = [{"id": "p1", "created_at": "2026-12-11T10:00:00", "target_draw_date": "2026-12-11"}]
    acc = [
        {"prediction_id": "p1", "result_id": "r10", "error_distance": 5.0},   # draw before it was made
        {"prediction_id": "p1", "result_id": "r12", "error_distance": 20.0},  # its own draw
        {"prediction_id": "p1", "result_id": "r15", "error_distance": 9.0},   # a later draw
    ]
    kept = own_draw_rows(acc, preds, RESULTS)
    assert [r["result_id"] for r in kept] == ["r12"]


def test_after_the_draw_hour_belongs_to_the_next_draw():
    # 12 Dec 14:00 UTC = 22:00 Manila, after that night's 9 PM draw
    preds = [{"id": "p2", "created_at": "2026-12-12T14:00:00"}]
    acc = [
        {"prediction_id": "p2", "result_id": "r12", "error_distance": 1.0},
        {"prediction_id": "p2", "result_id": "r15", "error_distance": 2.0},
    ]
    assert [r["result_id"] for r in own_draw_rows(acc, preds, RESULTS)] == ["r15"]


def test_one_row_even_with_duplicate_draw_rows_and_unknown_predictions():
    preds = [{"id": "p3", "created_at": "2026-12-11T01:00:00"}]
    acc = [
        {"prediction_id": "p3", "result_id": "r12", "error_distance": 3.0},
        {"prediction_id": "p3", "result_id": "r12b", "error_distance": 3.0},
        {"prediction_id": "ghost", "result_id": "r12", "error_distance": 3.0},
    ]
    kept = own_draw_rows(acc, preds, RESULTS)
    assert len(kept) == 1 and kept[0]["prediction_id"] == "p3"


def test_no_own_draw_row_means_no_row():
    preds = [{"id": "p4", "created_at": "2026-12-11T01:00:00"}]
    acc = [{"prediction_id": "p4", "result_id": "r15", "error_distance": 3.0}]
    assert own_draw_rows(acc, preds, RESULTS) == []


def test_historical_model_stats_ignores_neighbour_draw_rows(monkeypatch):
    from services import prediction_council as pc

    class DB:
        def get_prediction_accuracy(self, g):
            return [
                {"prediction_id": "a", "result_id": "r10", "error_distance": 1.0},
                {"prediction_id": "a", "result_id": "r12", "error_distance": 30.0},
                {"prediction_id": "b", "result_id": "r12", "error_distance": 10.0},
            ]

        def get_predictions(self, g, limit=1000):
            return [
                {"id": "a", "model_type": "DRL", "created_at": "2026-12-11T01:00:00"},
                {"id": "b", "model_type": "XGBoost", "created_at": "2026-12-11T01:00:00"},
            ]

        def get_results(self, g, limit=1000):
            return RESULTS

    monkeypatch.setattr(pc, "instantdb", DB())
    out = pc.historical_model_stats("lotto_6_42")
    assert out["by_model"]["DRL"] == {"count": 1, "avg_error_distance": 30.0}
    assert out["best_historical_models"] == ["XGBoost", "DRL"]


def test_drl_does_not_learn_from_neighbour_draw_rows():
    from ml_models.drl_agent import DRLAgent

    preds = [{"id": f"p{i}", "model_type": "DRL", "created_at": "2026-12-11T01:00:00",
              **{f"predicted_number_{k}": k + i for k in range(1, 7)}} for i in range(8)]
    # every row is scored against the 10 Dec draw, made before these picks existed
    acc = [{"prediction_id": p["id"], "result_id": "r10", "error_distance": 4.0} for p in preds]

    class DB:
        def get_predictions(self, g, limit=1000):
            return preds

        def get_results(self, g, limit=1000):
            return [dict(r, **{f"number_{k}": k for k in range(1, 7)}) for r in RESULTS]

    agent = DRLAgent()
    agent.learn_from_accuracy_records("lotto_6_42", acc, instantdb_client=DB())
    assert agent.model is None  # nothing left to learn from, so no update
