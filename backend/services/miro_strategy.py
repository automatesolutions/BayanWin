"""
Miro strategy: two-round LLM workflow (six specialist voices + chairman) over rich analytics context.
Produces six lottery numbers; advisory only — does not retrain base ML models.
Fallback: frequency vote across base model picks if LLM output is invalid.
"""
from __future__ import annotations

import json
import logging
import random
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from config import Config
from services.prediction_council import compute_overlap, historical_model_stats, stats_snapshot
from utils.frequency_analysis import get_hot_numbers, get_overdue_numbers
from utils.gaussian_summary import gaussian_distribution_bands
from utils.graph_aggregates import cooccurrence_edges, markov_ball_transitions
from utils.llm_client import LLMClient

logger = logging.getLogger(__name__)

COOCCURRENCE_EDGE_CAP = 45
MARKOV_EDGE_CAP = 45
OVERDUE_CAP = 15
# Diversity guard (2026-12-14). In 69 live runs the chairman took all six numbers from the base
# picks 48 times, shared 4+ numbers with one base pick 33 times (3 exact copies), and put the
# three hottest Ultra numbers (22, 14, 43) in about half of its tickets. Hot numbers do not
# carry over to the next draw (measured every week), so this only made Miro repeat the others.
MIRO_MAX_SHARED_WITH_ONE_MODEL = 3   # final ticket shares at most this many numbers with any base pick
MIRO_HOT_TOP_N = 5                   # "hottest" = this many most frequent numbers
MIRO_MAX_FROM_HOT_TOP = 1            # at most this many of them in the final ticket
MIRO_SWAP_NEAREST = 5                # a removed number is replaced by one of the nearest valid numbers
CARRY_OVER_DRAWS = 200               # draws checked for the hot-number carry-over fact
CARRY_OVER_WINDOW = 100              # "hot" = top 10 of the 100 draws before each checked draw

BASE_MODEL_ORDER = [
    "XGBoost",
    "DecisionTree",
    "MarkovChain",
    "AnomalyDetection",
    "NashHotFilter",
    "DRL",
]


def hot_carry_over(game_type: str) -> Optional[Dict[str, Any]]:
    """Do the 10 hottest numbers of the previous 100 draws show up more in the next draw?"""
    try:
        from utils.data_processor import get_historical_data

        df = get_historical_data(game_type, limit=CARRY_OVER_DRAWS + CARRY_OVER_WINDOW)
        cols = [f"number_{i}" for i in range(1, 7)]
        draws = [set(int(x) for x in row) for row in df.sort_values("draw_date")[cols].values.tolist()]
    except Exception as e:
        logger.warning("Miro carry-over check skipped: %s", e)
        return None
    if len(draws) <= CARRY_OVER_WINDOW:
        return None
    max_n = int(Config.GAMES[game_type]["max_number"])
    hits = []
    for i in range(CARRY_OVER_WINDOW, len(draws)):
        counts: Counter = Counter()
        for d in draws[i - CARRY_OVER_WINDOW:i]:
            counts.update(d)
        hot10 = {n for n, _ in sorted(counts.items(), key=lambda t: (-t[1], t[0]))[:10]}
        hits.append(len(hot10 & draws[i]))
    return {
        "draws_checked": len(hits),
        "hot10_mean_hits_next_draw": round(sum(hits) / len(hits), 3),
        "random_10_numbers_mean_hits": round(60 / max_n, 3),
        "meaning": "Hot numbers do not repeat in the next draw more than any other numbers. "
                   "Do not treat 'hot' as a reason to pick a number.",
    }


def _hot_top(game_type: str) -> List[int]:
    try:
        return [int(n) for n, _ in get_hot_numbers(game_type, top_n=MIRO_HOT_TOP_N)]
    except Exception as e:
        logger.warning("Miro hot list unavailable: %s", e)
        return []


def _base_pick_sets(predictions: Dict[str, Any]) -> List[set]:
    out = []
    for name in BASE_MODEL_ORDER:
        p = predictions.get(name)
        if isinstance(p, dict) and "error" not in p and isinstance(p.get("numbers"), list):
            try:
                out.append({int(x) for x in p["numbers"]})
            except (TypeError, ValueError):
                continue
    return out


def diversify_ticket(
    nums: List[int],
    predictions: Dict[str, Any],
    game_type: str,
    hot_top: Optional[List[int]] = None,
    rng: Optional[random.Random] = None,
) -> List[int]:
    """Make Miro's ticket its own: at most MIRO_MAX_SHARED_WITH_ONE_MODEL numbers shared with any
    base pick and at most MIRO_MAX_FROM_HOT_TOP of the hottest numbers. Each removed number is
    replaced by one of the nearest valid numbers, so the ticket sum barely moves."""
    rng = rng or random.Random()
    lo, hi = _game_bounds(game_type)
    hot = list(hot_top if hot_top is not None else _hot_top(game_type))
    bases = _base_pick_sets(predictions)
    ticket = [int(n) for n in nums]

    def ok_to_add(c: int, current: List[int]) -> bool:
        if c in current or c in hot:
            return False
        # c may not push any base pick's overlap past the limit (it may not fix it alone).
        return all(c not in b or len(b & set(current)) < MIRO_MAX_SHARED_WITH_ONE_MODEL for b in bases)

    for _ in range(12):
        in_hot = sorted((n for n in ticket if n in hot), key=hot.index)
        if len(in_hot) > MIRO_MAX_FROM_HOT_TOP:
            drop = rng.choice(in_hot)  # random, so no single hot number becomes a fixture
        else:
            worst = max(bases, key=lambda b: len(b & set(ticket)), default=set())
            shared = sorted(worst & set(ticket))
            if len(shared) <= MIRO_MAX_SHARED_WITH_ONE_MODEL:
                break
            drop = rng.choice(shared)
        rest = [n for n in ticket if n != drop]
        cands = [c for c in range(lo, hi + 1) if ok_to_add(c, rest)]
        if not cands:
            break
        cands.sort(key=lambda c: (abs(c - drop), c))
        ticket = rest + [rng.choice(cands[:MIRO_SWAP_NEAREST])]
    return sorted(ticket)


def build_miro_context(game_type: str, predictions: Dict[str, Any]) -> Dict[str, Any]:
    """Bounded JSON-serializable context for LLM rounds (graphs, stats, overlaps, base picks)."""
    game_cfg = Config.GAMES.get(game_type, {})
    co = cooccurrence_edges(game_type, limit_draws=2000)
    mk = markov_ball_transitions(game_type, limit_draws=2000)
    co_edges = (co.get("edges") or [])[:COOCCURRENCE_EDGE_CAP]
    mk_edges = (mk.get("edges") or [])[:MARKOV_EDGE_CAP]

    overdue = get_overdue_numbers(game_type)[:OVERDUE_CAP]
    gaussian_bands = gaussian_distribution_bands(game_type)

    preds_numeric = {
        k: v.get("numbers")
        for k, v in predictions.items()
        if isinstance(v, dict) and "error" not in v and isinstance(v.get("numbers"), list)
    }

    base_predictions_only = {k: v for k, v in preds_numeric.items() if k in BASE_MODEL_ORDER}

    return {
        "game_type": game_type,
        "game_rules": {
            "name": game_cfg.get("name"),
            "min_number": game_cfg.get("min_number"),
            "max_number": game_cfg.get("max_number"),
            "numbers_count": game_cfg.get("numbers_count", 6),
        },
        "base_predictions": base_predictions_only,
        "overlap_between_models": compute_overlap(predictions),
        "historical_error_by_model": historical_model_stats(game_type),
        "stats_hot_cold": stats_snapshot(game_type),
        "overdue_numbers": [{"number": n, "days_since": d} for n, d in overdue],
        "gaussian_sum_band": gaussian_bands.get("sum") if gaussian_bands else None,
        "gaussian_product_band": gaussian_bands.get("product") if gaussian_bands else None,
        "cooccurrence_top_edges": co_edges,
        "cooccurrence_meta": {"draws_used": co.get("draws_used")},
        "markov_top_edges": mk_edges,
        "markov_meta": {"transition_pairs": mk.get("transition_pairs")},
        "hot_number_carry_over": hot_carry_over(game_type),
        "diversity_rules": {
            "max_numbers_shared_with_any_one_base_prediction": MIRO_MAX_SHARED_WITH_ONE_MODEL,
            "max_numbers_from_hottest": MIRO_MAX_FROM_HOT_TOP,
            "hottest_numbers": _hot_top(game_type),
            "why": "Miro is the app's own line. Copying a base model, or repeating the hottest "
                   "numbers every draw, adds nothing for the user.",
        },
    }


def _game_bounds(game_type: str) -> Tuple[int, int]:
    g = Config.GAMES[game_type]
    return int(g["min_number"]), int(g["max_number"])


def _validate_numbers(nums: Any, lo: int, hi: int, need: int = 6) -> Optional[List[int]]:
    if not isinstance(nums, list) or len(nums) != need:
        return None
    out: List[int] = []
    seen = set()
    for x in nums:
        try:
            v = int(x)
        except (TypeError, ValueError):
            return None
        if v < lo or v > hi or v in seen:
            return None
        seen.add(v)
        out.append(v)
    return out


def deterministic_fallback_votes(predictions: Dict[str, Any], game_type: str) -> List[int]:
    """
    If LLM output fails: pick six numbers by vote frequency across base models, then fill gaps.
    Documented fallback so the pipeline does not break on bad JSON.
    """
    lo, hi = _game_bounds(game_type)
    counts: Counter = Counter()
    for name in BASE_MODEL_ORDER:
        p = predictions.get(name)
        if not isinstance(p, dict) or "error" in p:
            continue
        nums = p.get("numbers")
        if not isinstance(nums, list):
            continue
        for x in nums:
            try:
                v = int(x)
            except (TypeError, ValueError):
                continue
            if lo <= v <= hi:
                counts[v] += 1
    if not counts:
        return [lo, lo + 1, lo + 2, lo + 3, lo + 4, lo + 5]
    # Ties broken at random: breaking them by the smallest number made fallback tickets run low.
    tie = random.Random()
    ranked = [n for n, _ in sorted(counts.items(), key=lambda t: (-t[1], tie.random()))]
    chosen: List[int] = []
    for n in ranked:
        if n not in chosen:
            chosen.append(n)
        if len(chosen) >= 6:
            break
    for n in range(lo, hi + 1):
        if len(chosen) >= 6:
            break
        if n not in chosen:
            chosen.append(n)
    return diversify_ticket(sorted(chosen[:6]), predictions, game_type)


def run_miro_strategy_predict(game_type: str, predictions: Dict[str, Any], model: Optional[str] = None) -> List[int]:
    """
    Run two LLM JSON rounds; return six distinct ints in game bounds.
    Raises ValueError if LLM_API_KEY is missing.
    """
    if not Config.LLM_API_KEY:
        raise ValueError("LLM_API_KEY is not configured")

    lo, hi = _game_bounds(game_type)
    ctx = build_miro_context(game_type, predictions)
    llm = LLMClient(model=model)

    agent_system = (
        "You simulate six specialist analysts named exactly: XGBoost, DecisionTree, MarkovChain, "
        "AnomalyDetection, NashHotFilter, DRL. They respond to SHARED data only (no live web). "
        "Lottery draws are random; never claim improved odds or guaranteed wins. "
        "Output a single JSON object with key 'agents': array of exactly 6 objects, in this order: "
        "XGBoost, DecisionTree, MarkovChain, AnomalyDetection, NashHotFilter, DRL. "
        "Each object: {\"model\": string (same name), \"reaction_to_others\": string (one short paragraph), "
        "\"preferred_numbers\": number[] (optional, up to 8 distinct ints in the game's valid range), "
        "\"concerns\": string[] (max 3 short strings)}. JSON only."
    )
    agents_json = llm.chat_json(
        [{"role": "system", "content": agent_system}, {"role": "user", "content": json.dumps(ctx, default=str)}],
        temperature=0.35,
        max_tokens=1600,
    )

    chair_system = (
        "You are the chairman synthesizing advisory lottery analytics for an app. "
        f"Output JSON with key 'final_numbers': exactly {ctx['game_rules'].get('numbers_count', 6)} "
        f"distinct integers each between {lo} and {hi} inclusive for this game. "
        "Optionally include 'rationale': one short string (no winning claims). "
        "Respect the data: model disagreement, graph edges, overdue, historical errors, "
        "Gaussian sum band and product band (mean/std/min/max plus log_mean/log_std on products). "
        "hot_number_carry_over shows hot numbers do not repeat more than others: do not favour them. "
        "Follow diversity_rules: share at most "
        f"{MIRO_MAX_SHARED_WITH_ONE_MODEL} numbers with any one base prediction and use at most "
        f"{MIRO_MAX_FROM_HOT_TOP} of hottest_numbers; aim for a sum within one std of the sum band mean. "
        "JSON only."
    )
    chair_user = json.dumps(
        {
            "analytics_context": ctx,
            "round1_agents": agents_json.get("agents"),
            "task": "Choose final_numbers the app will display as one merged pick; be consistent with bounds.",
        },
        default=str,
    )
    final_json = llm.chat_json(
        [{"role": "system", "content": chair_system}, {"role": "user", "content": chair_user}],
        temperature=0.25,
        max_tokens=800,
    )

    nums = _validate_numbers(final_json.get("final_numbers"), lo, hi)
    if nums is not None:
        logger.info("Miro chairman produced valid final_numbers")
        return diversify_ticket(nums, predictions, game_type)

    # One repair pass: chairman must fix
    repair_system = (
        f"The previous reply was invalid. Output ONLY JSON: {{\"final_numbers\": [..]}} with exactly 6 distinct "
        f"integers from {lo} to {hi}. No commentary outside the object."
    )
    repair_user = json.dumps({"bad_prior": final_json, "context_summary": ctx.get("base_predictions")})
    try:
        repaired = llm.chat_json(
            [{"role": "system", "content": repair_system}, {"role": "user", "content": repair_user}],
            temperature=0.1,
            max_tokens=400,
        )
        nums2 = _validate_numbers(repaired.get("final_numbers"), lo, hi)
        if nums2 is not None:
            logger.info("Miro repair pass succeeded")
            return diversify_ticket(nums2, predictions, game_type)
    except Exception as e:
        logger.warning("Miro repair LLM call failed: %s", e)

    fb = deterministic_fallback_votes(predictions, game_type)
    logger.warning("Miro using deterministic frequency fallback from base models")
    return fb
