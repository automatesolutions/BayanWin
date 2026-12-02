"""Walk-forward backtest for the six core BayanWin models (offline, fixture data).

For each game and each of the last W draws: hide that draw and everything after it,
train a fresh model on the past, predict, and score against the hidden draw.

Scores match the weekly review's analyze.py:
  hits, error distance (Euclidean, sorted tickets), random-ticket error baseline against
  the same draws, share of random runs as good as the model (lower = better),
  ticket-sum z vs history, repeat rate, number coverage, invalid tickets, runtime, and
  rerun_same_rate: predict twice on the same trained instance with the same data (what the
  live app does between draws); 1.0 means every rerun gives the identical ticket.

Lottery draws are random: this measures ticket shape and health, not a way to win.

Usage (from backend/):
  python -m tests.ml.backtest --models MarkovChain,DRL --games all --window 40 --out bt.json
"""
import argparse
import json
import math
import os
import random
import statistics as st
import sys
import time

BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import numpy as np  # noqa: E402

from tests.ml.fake_db import GAMES, install  # noqa: E402

SLOW = {"XGBoost": 20, "DRL": 20}
ALL_MODELS = ["XGBoost", "DecisionTree", "MarkovChain", "AnomalyDetection", "NashHotFilter", "DRL"]
SEED = 20261130


def make_model(name):
    if name == "XGBoost":
        from ml_models.xgboost_model import XGBoostModel
        return XGBoostModel()
    if name == "DecisionTree":
        from ml_models.decision_tree import DecisionTreeModel
        return DecisionTreeModel()
    if name == "MarkovChain":
        from ml_models.markov_chain import MarkovChainModel
        return MarkovChainModel()
    if name == "AnomalyDetection":
        from ml_models.anomaly_detection import AnomalyDetectionModel
        return AnomalyDetectionModel()
    if name == "NashHotFilter":
        from ml_models.nash_hot_filter import NashHotFilterModel
        return NashHotFilterModel(mode="hybrid")
    if name == "DRL":
        from ml_models.drl_agent import DRLAgent
        return DRLAgent()
    raise ValueError(name)


def euclid(p, a):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(sorted(p), sorted(a))))


def valid(t, n_max):
    return isinstance(t, list) and len(t) == 6 and len(set(t)) == 6 and all(isinstance(x, int) and 1 <= x <= n_max for x in t)


def isolate_warm_start():
    """DRL loads and saves warm-start weights under backend/models (committed files).
    Point it at a temp copy so a backtest never overwrites them."""
    import glob
    import shutil
    import tempfile
    from config import Config
    tmp = tempfile.mkdtemp(prefix="bw-drl-")
    for f in glob.glob(os.path.join(BACKEND, "models", "drl_warm_start_*")):
        shutil.copy(f, tmp)
    Config.DRL_PARAMS["warm_start_path"] = os.path.join(tmp, "drl_warm_start")
    return tmp


def run(models, games, window, sims=1000, quiet=True):
    from config import Config
    isolate_warm_start()
    fake = install()
    out = {"seed": SEED, "window": window, "games": {}, "summary": {}}
    for g in games:
        n_max = Config.GAMES[g]["max_number"]
        draws = fake._draws[g]
        out["games"][g] = {}
        for m in models:
            w = min(window, SLOW.get(m, window))
            targets = draws[-w:]
            first = len(draws) - len(targets)
            rows, errors = [], []
            for i, tgt in enumerate(targets):
                fake.as_of(tgt["draw_date"])
                np.random.seed(SEED + i)
                random.seed(SEED + i)
                if "tensorflow" in sys.modules:
                    sys.modules["tensorflow"].random.set_seed(SEED + i)
                model = make_model(m)
                t0 = time.time()
                try:
                    if quiet:
                        _stdout, sys.stdout = sys.stdout, open(os.devnull, "w")
                    try:
                        ticket = [int(x) for x in model.predict(g)]
                        np.random.seed(SEED + 10_000 + i)
                        rerun = sorted(int(x) for x in model.predict(g))
                    finally:
                        if quiet:
                            sys.stdout.close()
                            sys.stdout = _stdout
                except Exception as e:  # a crash is a result too
                    errors.append(f"{tgt['draw_date']}: {type(e).__name__}: {e}")
                    continue
                actual = sorted(tgt[f"number_{k}"] for k in range(1, 7))
                # the newest draw the model could see; a model that copies it is echoing, not predicting
                last = sorted(draws[first + i - 1][f"number_{k}"] for k in range(1, 7))
                rows.append({"date": tgt["draw_date"], "ticket": sorted(ticket), "actual": actual,
                             "sec": (time.time() - t0) / 2, "valid": valid(ticket, n_max),
                             "rerun_same": rerun == sorted(ticket), "last": last})
            fake.as_of(None)
            out["games"][g][m] = score(rows, errors, draws, targets, n_max, sims)
            print(f"{g:18s} {m:16s} " + json.dumps({k: out['games'][g][m][k] for k in
                  ('n', 'mean_error', 'random_error', 'share_random_as_good', 'sum_z', 'repeat_rate', 'rerun_same_rate', 'coverage', 'last_draw_overlap', 'sec_mean')}),
                  flush=True)
    for m in models:
        per = [out["games"][g][m] for g in games if out["games"][g][m]["n"]]
        if per:
            out["summary"][m] = {k: round(st.fmean(p[k] for p in per), 4) for k in
                                 ("mean_hits", "mean_error", "random_error", "share_random_as_good", "sum_z",
                                  "repeat_rate", "rerun_same_rate", "coverage", "sec_mean", "last_draw_overlap",
                                  "expected_hits_random")}
            out["summary"][m]["invalid"] = sum(p["invalid"] for p in per)
            out["summary"][m]["crashes"] = sum(len(p["errors"]) for p in per)
    return out


def score(rows, errors, draws, targets, n_max, sims):
    rng = random.Random(SEED)
    ok = [r for r in rows if r["valid"]]
    if not ok:
        return {"n": 0, "invalid": len(rows) - len(ok), "errors": errors, "mean_hits": 0, "mean_error": 0,
                "random_error": 0, "share_random_as_good": 1, "sum_z": 0, "repeat_rate": 0, "rerun_same_rate": 0,
                "coverage": 0, "sec_mean": 0, "last_draw_overlap": 0, "expected_hits_random": round(36 / n_max, 4)}
    errs = [euclid(r["ticket"], r["actual"]) for r in ok]
    me = st.fmean(errs)
    base, better = [], 0
    for _ in range(sims):
        e = st.fmean(euclid(rng.sample(range(1, n_max + 1), 6), r["actual"]) for r in ok)
        base.append(e)
        better += e <= me
    hist_sums = [sum(d[f"number_{k}"] for k in range(1, 7)) for d in draws[:-len(targets)]]
    mu, sd = st.fmean(hist_sums), st.pstdev(hist_sums)
    reps = sum(a["ticket"] == b["ticket"] for a, b in zip(ok, ok[1:]))
    used = {x for r in ok for x in r["ticket"]}
    return {
        "n": len(ok), "invalid": len(rows) - len(ok), "errors": errors[:5],
        "mean_hits": round(st.fmean(len(set(r["ticket"]) & set(r["actual"])) for r in ok), 4),
        "expected_hits_random": round(36 / n_max, 4),
        "last_draw_overlap": round(st.fmean(len(set(r["ticket"]) & set(r["last"])) for r in ok), 4),
        "mean_error": round(me, 3), "random_error": round(st.fmean(base), 3),
        "share_random_as_good": round(better / sims, 4),
        "sum_z": round((st.fmean(sum(r["ticket"]) for r in ok) - mu) / sd, 3),
        "repeat_rate": round(reps / max(1, len(ok) - 1), 3),
        "rerun_same_rate": round(st.fmean(r["rerun_same"] for r in ok), 3),
        "coverage": round(len(used) / min(n_max, 6 * len(ok)), 3),
        "sec_mean": round(st.fmean(r["sec"] for r in ok), 3),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="all")
    ap.add_argument("--games", default="all")
    ap.add_argument("--window", type=int, default=40)
    ap.add_argument("--sims", type=int, default=1000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--set", action="append", default=[],
                    help="override a tunable, e.g. ml_models.markov_chain.FIRST_NUMBER_FROM_HISTORY=False")
    a = ap.parse_args()
    import importlib
    for item in a.set:
        target, value = item.split("=", 1)
        mod, const = target.rsplit(".", 1)
        setattr(importlib.import_module(mod), const, json.loads(value.lower()) if value.lower() in ("true", "false") else json.loads(value))
    models = ALL_MODELS if a.models == "all" else a.models.split(",")
    games = GAMES if a.games == "all" else a.games.split(",")
    res = run(models, games, a.window, a.sims)
    print(json.dumps(res["summary"], indent=1))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
