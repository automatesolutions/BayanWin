"""FastAPI application with API endpoints - Using InstantDB only."""
from fastapi import FastAPI, HTTPException, Query, Path, Body, Request, Header, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from datetime import datetime, date, timedelta
from services.instantdb_client import instantdb
from scrapers.google_sheets_scraper import GoogleSheetsScraper
from utils.frequency_analysis import get_hot_numbers, get_cold_numbers, get_overdue_numbers, calculate_frequency
from utils.error_distance_calculator import calculate_all_metrics
from utils.graph_aggregates import cooccurrence_edges, markov_ball_transitions, sankey_hot_model_votes
from utils.ttl_cache import get_or_set
from services.apify_ingest import collect_apify_rows, start_apify_actor_run
from services.prediction_council import run_council_report, load_latest_predictions_for_council
from services.memory_service import (
    build_memory_context_for_council,
    get_user_memory_record,
    upsert_user_memory,
)
from config import Config
from typing import Optional, Any, Dict, List, Tuple
from bisect import bisect_left, bisect_right
from pydantic import BaseModel
from openai import APIConnectionError, AuthenticationError, RateLimitError
import concurrent.futures
import asyncio
import json
import logging
import numpy as np
import queue
import threading

from services.miro_strategy import run_miro_strategy_predict, deterministic_fallback_votes
from jev.api import router as jev_router, get_jev, set_post_publish
from jev.router import RouteFailed

# Configure logging to show INFO level messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Short TTL JSON caches for heavy dashboard endpoints (per process; cleared on reload)
_stats_api_cache: Dict[Any, Any] = {}
_gaussian_api_cache: Dict[Any, Any] = {}


def _prev_preds_lists_from_rows(all_rows: List[Dict[str, Any]], model_name: str) -> List[Any]:
    """Up to 5 prior numeric rows for this model_type from a shared get_predictions page."""
    prev_preds: List[Any] = []
    for prev_pred in all_rows:
        if prev_pred.get('model_type') != model_name:
            continue
        prev_preds.append(
            [
                prev_pred.get('predicted_number_1'),
                prev_pred.get('predicted_number_2'),
                prev_pred.get('predicted_number_3'),
                prev_pred.get('predicted_number_4'),
                prev_pred.get('predicted_number_5'),
                prev_pred.get('predicted_number_6'),
            ]
        )
        if len(prev_preds) >= 5:
            break
    while len(prev_preds) < 5:
        prev_preds.append(None)
    return prev_preds[:5]


def _http_exception_from_llm_error(exc: Exception) -> HTTPException:
    """Map OpenAI client errors to HTTP responses with actionable messages."""
    if isinstance(exc, AuthenticationError):
        return HTTPException(
            status_code=401,
            detail=(
                "LLM API key was rejected. For OpenAI, keys normally start with sk- or sk-proj-. "
                "If yours looks like k-proj-..., add the missing leading s. "
                "Check LLM_API_KEY and LLM_BASE_URL in .env, then restart the server."
            ),
        )
    if isinstance(exc, RateLimitError):
        return HTTPException(
            status_code=429,
            detail="LLM rate limit exceeded. Try again in a few minutes.",
        )
    if isinstance(exc, APIConnectionError):
        return HTTPException(
            status_code=502,
            detail=f"Could not reach LLM API: {exc!s}",
        )
    return HTTPException(status_code=500, detail=str(exc))


def convert_to_python_types(obj):
    """Convert numpy types to native Python types for JSON serialization."""
    if isinstance(obj, dict):
        return {k: convert_to_python_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_python_types(item) for item in obj]
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    else:
        return obj

# Initialize FastAPI app
app = FastAPI(
    title="Lotto Prediction API",
    description="API for lottery predictions using ML models - InstantDB only",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jev_router)

# ML models load on first use, not at startup: TensorFlow (~7 s) and XGBoost (~3 s)
# made every cold start slow, including requests that only read lotto results.
_ml_models: Optional[Dict[str, Any]] = None
_ml_lock = threading.Lock()


def ml_models() -> Dict[str, Any]:
    global _ml_models
    with _ml_lock:
        if _ml_models is None:
            from ml_models.xgboost_model import XGBoostModel
            from ml_models.decision_tree import DecisionTreeModel
            from ml_models.markov_chain import MarkovChainModel
            from ml_models.anomaly_detection import AnomalyDetectionModel
            from ml_models.drl_agent import DRLAgent
            from ml_models.nash_hot_filter import NashHotFilterModel

            _ml_models = {
                'XGBoost': XGBoostModel(),
                'DecisionTree': DecisionTreeModel(),
                'MarkovChain': MarkovChainModel(),
                'AnomalyDetection': AnomalyDetectionModel(),
                'NashHotFilter': NashHotFilterModel(mode='hybrid'),
                'DRL': DRLAgent(),
            }
        return _ml_models


def _run_route_sync(task: str, payload: Any, impls: Dict[str, Any], cache_key: Optional[str] = None):
    """Run a Jev route from a worker thread (the prediction pipeline is synchronous)."""
    jev = get_jev()
    return asyncio.run(jev.router.run(task, payload, impls, cache_key=cache_key))

# Pydantic models for request/response validation
class ScrapeRequest(BaseModel):
    # Date parameters not needed for Google Sheets (reads all data)
    # Kept for API compatibility
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    game_type: Optional[str] = None  # If specified, only scrape this game
    full_sync: Optional[bool] = False  # Full CSV + reset ingest cursor (reconciliation)

class CalculateAccuracyRequest(BaseModel):
    result_id: str  # Changed to string for InstantDB IDs
    game_type: str

class AutoCalculateAccuracyRequest(BaseModel):
    game_type: Optional[str] = None


class ApifyIngestRequest(BaseModel):
    run_id: str
    game_type: Optional[str] = None


class CouncilReportRequest(BaseModel):
    predictions: Optional[Dict[str, Any]] = None
    use_latest: bool = False
    user_key: Optional[str] = None


class MemoryUpsertRequest(BaseModel):
    user_key: str
    pinned_games: Optional[str] = None
    preferences: Optional[str] = None
    last_summary: Optional[str] = None


class SankeyRequest(BaseModel):
    predictions: Dict[str, Any]


@app.get("/api/games")
async def get_games():
    """List available games."""
    games = []
    for game_id, game_info in Config.GAMES.items():
        games.append({
            'id': game_id,
            'name': game_info['name'],
            'min_number': game_info['min_number'],
            'max_number': game_info['max_number'],
            'numbers_count': game_info['numbers_count']
        })
    return games

@app.get("/api/results/{game_type}")
async def get_results(
    game_type: str = Path(..., description="Game type identifier"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(50, ge=1, le=100, description="Items per page")
):
    """Get historical results for a game."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    
    offset = (page - 1) * limit
    jev = get_jev()
    total = None
    served_from_cache = False
    if page == 1:
        # Jev cache: fresh for 30 s after a draw, 5 min otherwise; a publish invalidates it at once.
        results, served_from_cache = await asyncio.to_thread(jev.cache.latest, game_type, limit)
        has_more = len(results) == limit
    else:
        results, total, has_more = instantdb.get_results_with_total(
            game_type, limit=limit, offset=offset, order_by='draw_date.desc'
        )
    
    results_data = []
    for result in results:
        results_data.append({
            'id': result.get('id'),
            'draw_date': result.get('draw_date'),
            'draw_number': result.get('draw_number'),
            'numbers': [
                result.get('number_1'), result.get('number_2'), result.get('number_3'),
                result.get('number_4'), result.get('number_5'), result.get('number_6')
            ],
            'jackpot': result.get('jackpot'),
            'winners': result.get('winners'),
            'created_at': result.get('created_at')
        })
    
    out: Dict[str, Any] = {
        'results': results_data,
        'page': page,
        'limit': limit,
        'has_more': has_more,
        'last_synced_at': jev.cache.last_synced_at.get(game_type),
        'cached': served_from_cache,
    }
    if total is not None:
        out['total'] = total
    return out

def first_draw_after(pred_date: date, draw_dates_sorted: List[date], max_days: int = 7) -> Optional[date]:
    """The one draw a prediction is scored against: the first draw strictly after the
    prediction date, within max_days. Each prediction gets one accuracy row, so DRL and
    Miro learn from each pick's own draw instead of 2-3 draws per pick."""
    i = bisect_right(draw_dates_sorted, pred_date)
    if i < len(draw_dates_sorted) and (draw_dates_sorted[i] - pred_date).days <= max_days:
        return draw_dates_sorted[i]
    return None


async def auto_calculate_accuracy_for_new_results(
    game_type: str = None,
    *,
    results_limit: Optional[int] = None,
    predictions_limit: Optional[int] = None,
):
    """
    Automatically match predictions to results and calculate accuracy.
    This runs after scraping to populate the Error Distance Analysis dashboard.
    Use results_limit / predictions_limit to cap work (e.g. post-scrape: recent rows only).
    """
    games_to_process = [game_type] if game_type else Config.GAMES.keys()
    rl = results_limit if results_limit is not None else Config.ACCURACY_AUTO_RESULTS_LIMIT
    pl = predictions_limit if predictions_limit is not None else Config.ACCURACY_AUTO_PREDICTIONS_LIMIT

    total_calculated = 0

    for game in games_to_process:
        try:
            # Newest-first; limit avoids scanning the full history after each small sheet update
            all_results = instantdb.get_results(game, limit=rl, offset=0, order_by='draw_date.desc')
            valid_results = []

            for r in all_results:
                draw_date = r.get('draw_date')
                if not draw_date:
                    continue

                # Validate that result has all required numbers
                if not all(r.get(f'number_{i}') for i in range(1, 7)):
                    continue

                valid_results.append(r)

            if not valid_results:
                logger.info(f"No valid results found for {game}")
                continue

            logger.info(f"Found {len(valid_results)} valid results for {game} (limit={rl})")

            predictions = instantdb.get_predictions(game, limit=pl)
            logger.info(f"Found {len(predictions)} predictions for {game} (limit={pl})")

            candidate_result_ids = {str(r.get('id')) for r in valid_results if r.get('id')}
            existing_accuracy = instantdb.get_prediction_accuracy(game)
            # A prediction that already has any accuracy row is not scored again.
            already_scored = {str(acc.get('prediction_id')) for acc in existing_accuracy if acc.get('prediction_id')}
            existing_pairs = set()
            for acc in existing_accuracy:
                pred_id = acc.get('prediction_id')
                res_id = acc.get('result_id')
                if pred_id and res_id:
                    sid = str(res_id)
                    if sid in candidate_result_ids:
                        existing_pairs.add((str(pred_id), sid))

            logger.info(
                "Considering %s existing accuracy pair(s) for this result window (of %s loaded)",
                len(existing_pairs),
                len(existing_accuracy),
            )
            calculated_count = 0
            
            # Helper function to parse date strings
            def parse_date_str(s):
                if not s:
                    return None
                d = s.split('T')[0] if 'T' in s else s[:10]
                try:
                    return datetime.strptime(d, '%Y-%m-%d').date()
                except:
                    return None
            
            # Pre-parse result dates
            results_with_date = [
                (r, parse_date_str(r.get('draw_date')))
                for r in valid_results
            ]
            results_with_date = [(r, d) for (r, d) in results_with_date if d is not None]
            # Duplicate rows for one draw date: keep the first, so a pick is scored once.
            one_per_date = {}
            for r, d in results_with_date:
                one_per_date.setdefault(d, r)
            results_with_date = [(r, d) for d, r in one_per_date.items()]
            draw_dates_sorted = sorted(d for _, d in results_with_date)

            # Predictions sorted by prediction date — use bisect instead of scanning all preds per result
            pred_dated: List[Tuple[date, Any]] = []
            for p in predictions:
                td = p.get('target_draw_date')
                if not td:
                    ca = p.get('created_at')
                    if ca:
                        td = ca.split('T')[0] if 'T' in ca else ca[:10]
                        logger.debug(
                            "Using created_at as fallback for prediction %s: %s",
                            p.get('id'),
                            td,
                        )
                    else:
                        continue
                pred_date_obj = parse_date_str(td)
                if pred_date_obj:
                    pred_dated.append((pred_date_obj, p))
            pred_dated.sort(key=lambda x: x[0])
            pred_dates_sorted = [x[0] for x in pred_dated]
            
            # Find matching predictions for each result
            for idx, (r, result_date_obj) in enumerate(results_with_date):
                result_id = str(r.get('id'))
                matching_predictions = []
                
                if idx < 3:
                    logger.debug(
                        "Processing result #%s: draw_date=%s, result_id=%s",
                        idx + 1,
                        result_date_obj,
                        result_id,
                    )

                # pred_date < result_date and within 7 calendar days => pred_date in [result-7d, result-1d]
                window_start = result_date_obj - timedelta(days=7)
                i_lo = bisect_left(pred_dates_sorted, window_start)
                i_hi = bisect_left(pred_dates_sorted, result_date_obj)
                for j in range(i_lo, i_hi):
                    pred_date_obj, p = pred_dated[j]
                    if first_draw_after(pred_date_obj, draw_dates_sorted) != result_date_obj:
                        continue  # this pick belongs to an earlier draw
                    matching_predictions.append(p)
                    logger.debug(
                        "Match: prediction %s (%s) → result %s (%s)",
                        p.get('id'),
                        pred_date_obj,
                        result_id,
                        result_date_obj,
                    )
                
                for prediction in matching_predictions:
                    pred_id = str(prediction.get('id'))
                    
                    # Check if this pair (or this prediction) already has accuracy calculated
                    if (pred_id, result_id) in existing_pairs or pred_id in already_scored:
                        continue
                    
                    # Calculate accuracy automatically
                    try:
                        predicted = [
                            prediction.get('predicted_number_1'),
                            prediction.get('predicted_number_2'),
                            prediction.get('predicted_number_3'),
                            prediction.get('predicted_number_4'),
                            prediction.get('predicted_number_5'),
                            prediction.get('predicted_number_6')
                        ]
                        actual = [
                            r.get('number_1'), r.get('number_2'),
                            r.get('number_3'), r.get('number_4'),
                            r.get('number_5'), r.get('number_6')
                        ]
                        
                        # Validate numbers
                        if not all(isinstance(n, (int, float)) and n > 0 for n in predicted + actual):
                            continue
                        
                        metrics = calculate_all_metrics(predicted, actual)
                        # Convert numpy types to native Python types for JSON serialization
                        metrics_clean = convert_to_python_types(metrics)
                        
                        accuracy_data = {
                            'prediction_id': pred_id,
                            'result_id': result_id,
                            'error_distance': float(metrics_clean.get('error_distance')),
                            'numbers_matched': int(metrics_clean.get('numbers_matched')),
                            'distance_metrics': metrics_clean,
                            'calculated_at': datetime.now().isoformat()
                        }
                        
                        instantdb.create_prediction_accuracy(game, accuracy_data)
                        existing_pairs.add((pred_id, result_id))
                        already_scored.add(pred_id)
                        calculated_count += 1
                        total_calculated += 1
                        
                        logger.debug(
                            "Auto-calculated accuracy for %s prediction %s vs result %s",
                            game,
                            pred_id,
                            result_id,
                        )
                    except Exception as e:
                        logger.warning(f"Failed to auto-calculate accuracy for {game} prediction {pred_id} vs result {result_id}: {e}")
                        import traceback
                        logger.debug(traceback.format_exc())
                        continue
            
            if calculated_count > 0:
                logger.info(f"Auto-calculated {calculated_count} accuracy records for {game}")
                
        except Exception as e:
            logger.error(f"Error in auto_calculate_accuracy_for_new_results for {game}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Continue processing other games even if one fails
            continue
    
    logger.info(f"Auto-calculation completed. Total calculated: {total_calculated}")
    return total_calculated


def _jev_post_publish(game_type: str) -> None:
    """Runs in Jev's background queue after a result is published: refresh caches, accuracy, DRL."""
    _stats_api_cache.pop(game_type, None)
    _gaussian_api_cache.pop(game_type, None)
    try:
        from utils.graph_aggregates import _graph_agg_cache

        for key in [k for k in _graph_agg_cache if k and k[0] == game_type]:
            _graph_agg_cache.pop(key, None)
    except Exception:
        pass
    asyncio.run(_post_scrape_accuracy_and_drl(game_type))


set_post_publish(_jev_post_publish)


async def _post_scrape_accuracy_and_drl(game_type: Optional[str]) -> None:
    """Run after scrape response is sent so the client is not blocked on accuracy + DRL."""
    try:
        accuracy_count = await auto_calculate_accuracy_for_new_results(
            game_type,
            results_limit=Config.ACCURACY_POST_SCRAPE_RESULTS_LIMIT,
            predictions_limit=Config.ACCURACY_POST_SCRAPE_PREDICTIONS_LIMIT,
        )
        if accuracy_count > 0:
            logger.info(
                "Post-scrape: auto-calculated %s accuracy records",
                accuracy_count,
            )
            if game_type:
                try:
                    # learn_from_accuracy_records loads predictions/results internally; pass full accuracy list
                    ml_models()['DRL'].learn_from_accuracy_records(
                        game_type,
                        instantdb.get_prediction_accuracy(game_type),
                        instantdb,
                    )
                except Exception as e:
                    logger.warning(
                        "Failed to update DRL after post-scrape auto-calculate (non-critical): %s",
                        e,
                    )
    except Exception as e:
        logger.warning("Post-scrape auto-calculate accuracy failed (non-critical): %s", e)


@app.get("/api/accuracy/diagnostics/{game_type}")
async def get_accuracy_diagnostics(game_type: str = Path(...)):
    """
    Get diagnostic information about predictions, results, and accuracy records.
    Helps debug why accuracy calculation might not be working.
    """
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    
    try:
        results = instantdb.get_results(game_type, limit=1000)
        predictions = instantdb.get_predictions(game_type, limit=1000)
        accuracy_records = instantdb.get_prediction_accuracy(game_type)
        
        # Sample some dates for debugging - show first AND last dates
        sample_result_dates = [r.get('draw_date') for r in results[:10] if r.get('draw_date')]
        sample_prediction_dates = [p.get('target_draw_date') or p.get('created_at') for p in predictions[:10] if p.get('target_draw_date') or p.get('created_at')]
        
        # Get date ranges
        result_dates_all = [r.get('draw_date') for r in results if r.get('draw_date')]
        prediction_dates_all = [p.get('target_draw_date') or p.get('created_at') for p in predictions if p.get('target_draw_date') or p.get('created_at')]
        
        result_date_range = None
        if result_dates_all:
            result_date_range = {
                'earliest': min(result_dates_all),
                'latest': max(result_dates_all)
            }
        
        prediction_date_range = None
        if prediction_dates_all:
            prediction_date_range = {
                'earliest': min(prediction_dates_all),
                'latest': max(prediction_dates_all)
            }
        
        # Check for overlapping dates
        overlapping_dates = []
        if result_dates_all and prediction_dates_all:
            result_dates_set = set([d.split('T')[0] for d in result_dates_all])
            prediction_dates_set = set([d.split('T')[0] for d in prediction_dates_all])
            overlapping_dates = list(result_dates_set.intersection(prediction_dates_set))[:10]
        
        return {
            'game_type': game_type,
            'total_results': len(results),
            'total_predictions': len(predictions),
            'total_accuracy_records': len(accuracy_records),
            'sample_result_dates': sample_result_dates,
            'sample_prediction_dates': sample_prediction_dates,
            'result_date_range': result_date_range,
            'prediction_date_range': prediction_date_range,
            'overlapping_dates': overlapping_dates,
            'dates_match': len(overlapping_dates) > 0,
            'has_valid_results': any(all(r.get(f'number_{i}') for i in range(1, 7)) for r in results),
            'has_valid_predictions': any(all(p.get(f'predicted_number_{i}') for i in range(1, 7)) for p in predictions),
            'diagnosis': _diagnose_matching_issue(len(predictions), len(results), len(overlapping_dates), prediction_date_range, result_date_range)
        }
    except Exception as e:
        logger.error(f"Error in diagnostics: {e}")
        raise HTTPException(status_code=500, detail=str(e))

def _diagnose_matching_issue(pred_count, result_count, overlap_count, pred_range, result_range):
    """Diagnose why predictions and results aren't matching."""
    if pred_count == 0:
        return "No predictions found. Generate predictions first."
    if result_count == 0:
        return "No results found. Scrape lottery results first."
    if overlap_count > 0:
        return f"Found {overlap_count} matching dates! Predictions should match to results."
    if pred_range and result_range:
        return f"Date mismatch: Predictions are from {pred_range['earliest']} to {pred_range['latest']}, but results are from {result_range['earliest']} to {result_range['latest']}. You need results from the same time period as your predictions."
    return "Unable to determine issue. Check date formats."

@app.post("/api/accuracy/auto-calculate")
async def trigger_auto_calculate_accuracy(
    request: AutoCalculateAccuracyRequest = Body(...)
):
    """
    Manually trigger auto-calculation of accuracy for matching predictions and results.
    This can be called to populate the Error Distance Analysis dashboard.
    """
    try:
        game_type = request.game_type
        logger.info(f"Manual trigger: Auto-calculating accuracy for {game_type or 'all games'}")
        
        # First, get diagnostics
        if game_type:
            results = instantdb.get_results(game_type, limit=1000)
            predictions = instantdb.get_predictions(game_type, limit=1000)
            
            if len(results) == 0:
                return {
                    'success': False,
                    'total_calculated': 0,
                    'message': f'No results found for {game_type}. Please scrape results first.',
                    'diagnostics': {
                        'results_count': 0,
                        'predictions_count': len(predictions)
                    }
                }
            
            if len(predictions) == 0:
                return {
                    'success': False,
                    'total_calculated': 0,
                    'message': f'No predictions found for {game_type}. Please generate predictions by clicking "⚡ Generate Predictions" button first. If you already generated predictions, they might be in a different game type or not saved to the database.',
                    'diagnostics': {
                        'results_count': len(results),
                        'predictions_count': 0
                    }
                }
        
        total_calculated = await auto_calculate_accuracy_for_new_results(game_type)
        
        # Get additional diagnostics if no records calculated
        if total_calculated == 0 and game_type:
            results = instantdb.get_results(game_type, limit=1000)
            predictions = instantdb.get_predictions(game_type, limit=1000)
            accuracy_records = instantdb.get_prediction_accuracy(game_type)
            
            message = f'No new accuracy records calculated. '
            if len(predictions) == 0:
                message += 'No predictions found. Please generate predictions first.'
            elif len(results) == 0:
                message += 'No results found. Please scrape results first.'
            elif len(accuracy_records) > 0:
                message += f'All {len(predictions)} predictions are already matched to results.'
            else:
                message += 'Predictions and results dates do not match. The system looks for exact matches or predictions made up to 7 days before a result.'
        else:
            message = f'Successfully calculated {total_calculated} accuracy records' if total_calculated > 0 else 'No new accuracy records calculated.'
        
        return {
            'success': True,
            'total_calculated': total_calculated,
            'message': message
        }
    except Exception as e:
        logger.error(f"Error in manual auto-calculate: {e}")
        import traceback
        error_trace = traceback.format_exc()
        logger.error(error_trace)
        # Return more detailed error message
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to calculate accuracy: {str(e)}. Check server logs for details."
        )


# A visitor's "Check for new draws" may sync a game at most this often; Jev's own schedule does the rest.
QUICK_SYNC_MIN_SECONDS = 30


async def _jev_quick_sync(game_type: Optional[str]) -> Dict[str, Any]:
    """Incremental check through Jev (validate -> trust -> publish), rate-limited per game."""
    if game_type and game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail=f"Invalid game type: {game_type}")
    jev = get_jev()
    games = [game_type] if game_type else list(Config.GOOGLE_SHEETS)
    now = jev.now()
    per_game: Dict[str, Any] = {}
    for g in games:
        last = jev.last_sync.get(g)
        if last is not None and (now - last).total_seconds() < QUICK_SYNC_MIN_SECONDS:
            per_game[g] = {"skipped": "synced in the last 30 seconds", "added": 0}
            continue
        res = await jev.sync_game(g, "manual_check")
        if res.get("ok") is False:
            per_game[g] = {"error": res.get("error"), "added": 0}
        else:
            per_game[g] = {"added": len(res.get("published") or []), "held": len(res.get("held") or [])}
    added = sum(v.get("added", 0) for v in per_game.values())
    errors = {g: v["error"] for g, v in per_game.items() if v.get("error")}
    if errors and added == 0 and len(errors) == len(games):
        raise HTTPException(status_code=502, detail=f"Couldn't read the Sheet: {errors}")
    return {
        "success": True,
        "stats": {"total_new": added, "games": per_game,
                  "games_updated": [g for g, v in per_game.items() if v.get("added")]},
        "full_sync": False,
        "timestamp": datetime.now().isoformat(),
        "message": f"Sheets: {added} new" if added else "No new data to add (may already exist)",
    }


async def _execute_sheets_scrape(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks,
    full_sync: Optional[bool],
) -> Dict[str, Any]:
    """Shared implementation for /api/scrape and /api/cron/ingest-sheets."""
    logger.info("Starting scrape operation...")
    use_full_sync = bool(request.full_sync) or (full_sync is True)
    if not use_full_sync:
        return await _jev_quick_sync(request.game_type)
    scraper = GoogleSheetsScraper()

    try:
        if request.game_type:
            if request.game_type not in Config.GAMES:
                raise HTTPException(status_code=400, detail=f"Invalid game type: {request.game_type}")

            logger.info("Scraping single game: %s (full_sync=%s)", request.game_type, use_full_sync)
            game_stats = await scraper.scrape_game(request.game_type, full_sync=use_full_sync)

            _ex = game_stats.get('existing_in_db')
            stats = {
                'total_games': 1,
                'games': {request.game_type: game_stats},
                'summary': {
                    'total_results_in_sheets': game_stats.get('total_in_sheet', 0),
                    'total_existing_in_db': _ex if isinstance(_ex, int) else None,
                    'total_new_results': game_stats.get('new_results', 0),
                    'total_added': game_stats.get('added', 0)
                }
            }
        else:
            logger.info("Scraping all games (full_sync=%s)", use_full_sync)
            stats = await scraper.scrape_all_games(full_sync=use_full_sync)

        logger.info(f"Scrape completed. Stats: {stats}")
    except Exception as scrape_error:
        logger.error(f"Scrape operation failed: {scrape_error}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Scraping failed: {str(scrape_error)}"
        )

    total_added = stats.get('summary', {}).get('total_added', 0)
    has_errors = any(
        game_stats.get('error') for game_stats in stats.get('games', {}).values()
    )

    logger.info(f"Scraping summary: {total_added} results added, errors: {has_errors}")
    logger.info(f"Game stats: {stats.get('games', {})}")

    if has_errors and total_added == 0:
        error_details = {
            game: game_stats.get('error', 'Unknown error')
            for game, game_stats in stats.get('games', {}).items()
            if game_stats.get('error')
        }
        logger.error(f"All scraping failed: {error_details}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to scrape data: {error_details}"
        )

    games_payload = stats.get('games', {}) or {}
    sync_modes = {
        gt: (gs or {}).get('sync_mode')
        for gt, gs in games_payload.items()
        if isinstance(gs, dict) and gs.get('sync_mode')
    }
    _tie = stats.get('summary', {}).get('total_existing_in_db')
    frontend_stats = {
        'total_new': total_added,
        'total_duplicates': _tie if isinstance(_tie, int) else 0,
        'games_updated': [
            game_type for game_type, game_stats in games_payload.items()
            if game_stats.get('added', 0) > 0
        ],
        'summary': stats.get('summary', {}),
        'games': games_payload,
        'sync_modes': sync_modes,
    }

    # Apify used to run here and the request waited for the whole actor run (minutes).
    # It now runs after the response, and its rows go through Jev's validation and trust rules.
    apify_result = None
    if getattr(Config, "APIFY_AUTO_INGEST", True) and Config.APIFY_API_TOKEN and getattr(Config, "APIFY_ACTOR_ID", None):
        background_tasks.add_task(_apify_background_ingest, request.game_type)
        apify_result = {"scheduled": True}

    combined_added = total_added
    for gt, gs in games_payload.items():
        if isinstance(gs, dict) and gs.get('added', 0) > 0:
            get_jev().cache.invalidate(gt)

    msg_core = f"Sheets: {total_added} new" if total_added > 0 else "No new data to add (may already exist)"

    response: Dict[str, Any] = {
        'success': True,
        'stats': frontend_stats,
        'full_sync': use_full_sync,
        'timestamp': datetime.now().isoformat(),
        'message': msg_core,
    }
    if apify_result is not None:
        response["apify_ingest"] = apify_result

    if combined_added == 0 and not has_errors:
        logger.info("No new data added - all results may already exist in database")
    else:
        logger.info(f"✅ Sheets: {combined_added} new results to InstantDB")

    if combined_added > 0:
        background_tasks.add_task(_post_scrape_accuracy_and_drl, request.game_type)

    return response


@app.post("/api/cron/ingest-sheets")
async def cron_ingest_sheets(
    background_tasks: BackgroundTasks,
    x_scrape_cron_secret: Optional[str] = Header(None, alias="X-Scrape-Cron-Secret"),
):
    """
    Secured entry for Google Cloud Scheduler (or any cron) to update InstantDB from Google Sheets
    when no user has the site open. Set CRON_SCRAPE_SECRET in Cloud Run env and the same value
    in the scheduler's HTTP target header.
    """
    if not Config.CRON_SCRAPE_SECRET:
        raise HTTPException(
            status_code=503,
            detail="CRON_SCRAPE_SECRET is not configured. Add it in Cloud Run environment variables to enable this endpoint.",
        )
    if not x_scrape_cron_secret or x_scrape_cron_secret != Config.CRON_SCRAPE_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Scrape-Cron-Secret header")

    try:
        return await _execute_sheets_scrape(
            ScrapeRequest(game_type=None, full_sync=False),
            background_tasks,
            full_sync=None,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in cron ingest: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")


@app.post("/api/scrape")
async def scrape_data(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks,
    full_sync: Optional[bool] = Query(None, description="If true, full CSV reconcile and reset sheet ingest cursor (overrides body when true)"),
):
    """Trigger data scraping from Google Sheets. Can scrape all games or a specific game."""
    try:
        return await _execute_sheets_scrape(request, background_tasks, full_sync)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in scrape endpoint: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Scraping failed: {str(e)}"
        )


async def _ingest_apify_via_jev(run_id: str, game_type: Optional[str]) -> Dict[str, Any]:
    """Apify is a scraper source: Jev validates its rows and applies the trust rules in jev.toml."""
    collected = await asyncio.to_thread(collect_apify_rows, run_id, game_type)
    jev = get_jev()
    by_game: Dict[str, Any] = {}
    total_published = 0
    for gt, rows in collected["rows_by_game"].items():
        if not rows:
            continue
        res = await jev.ingest_scraper_rows(gt, rows, source="apify")
        by_game[gt] = {k: res.get(k) for k in ("published", "held", "rejected")}
        total_published += len(res.get("published") or [])
    return {
        "run_id": run_id,
        "items_received": collected["items_received"],
        "skipped_unparsed": collected["skipped_unparsed"],
        "total_added": total_published,
        "by_game": by_game,
    }


async def _apify_background_ingest(game_type: Optional[str]) -> None:
    try:
        run_id = await asyncio.to_thread(start_apify_actor_run, game_type)
        if run_id:
            await _ingest_apify_via_jev(run_id, game_type)
    except Exception as e:
        logger.warning("Background Apify ingest failed (non-critical): %s", e)


@app.post("/api/ingest/apify")
async def ingest_apify_dataset(request: ApifyIngestRequest):
    """Poll Apify run dataset, normalize rows, dedupe, write to InstantDB (additive to Sheets)."""
    if not Config.APIFY_API_TOKEN:
        raise HTTPException(status_code=503, detail="APIFY_API_TOKEN is not configured")
    if request.game_type and request.game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game_type")
    try:
        result = await _ingest_apify_via_jev(request.run_id, request.game_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Apify ingest failed")
        raise HTTPException(status_code=500, detail=str(e))

    return {"success": True, **result, "timestamp": datetime.now().isoformat()}


@app.post("/api/webhooks/apify")
async def apify_webhook(
    req: Request,
    x_apify_secret: Optional[str] = Header(None, alias="X-Webhook-Secret"),
):
    """Optional webhook: same ingest as POST /api/ingest/apify when Apify notifies a finished run."""
    if Config.APIFY_WEBHOOK_SECRET:
        if x_apify_secret != Config.APIFY_WEBHOOK_SECRET:
            raise HTTPException(status_code=401, detail="Invalid webhook secret")
    try:
        body = await req.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Expected JSON body")

    run_id = body.get("runId") or body.get("run_id") or body.get("resource", {}).get("defaultRunId")
    if not run_id:
        raise HTTPException(status_code=400, detail="runId not found in payload")

    game_type = body.get("game_type")
    if game_type and game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game_type")

    if not Config.APIFY_API_TOKEN:
        raise HTTPException(status_code=503, detail="APIFY_API_TOKEN is not configured")

    try:
        result = await _ingest_apify_via_jev(str(run_id), game_type)
    except Exception as e:
        logger.exception("Apify webhook ingest failed")
        raise HTTPException(status_code=500, detail=str(e))

    return {"success": True, **result}


def _emit_predict_stream(stream_queue: Optional[queue.Queue], obj: Dict[str, Any]) -> None:
    if stream_queue is not None:
        stream_queue.put(json.dumps(obj, default=str) + "\n")


def _prediction_pipeline(
    game_type: str,
    include_council: bool,
    stream_queue: Optional[queue.Queue] = None,
    dry_run: bool = False,
) -> Optional[Dict[str, Any]]:
    """Run six core models + Miro, optionally pushing NDJSON events to stream_queue.

    dry_run=True runs every model but writes nothing: no prediction rows, no accuracy
    rows, no Miro LLM call or route cache, no council. Used by the weekly ML review's
    E2E tests so they never add rows to production data.
    """
    import time

    target_draw_date = date.today().isoformat()
    game_name = Config.GAMES[game_type]['name']

    print("=" * 80)
    print(f"STARTING PREDICTION GENERATION FOR {game_name}")
    print(f"   Game Type: {game_type}")
    print(f"   Target Date: {target_draw_date}")
    print("=" * 80)
    logger.info("=" * 80)
    logger.info(f"🎯 STARTING PREDICTION GENERATION FOR {game_name}")
    logger.info(f"   Game Type: {game_type}")
    logger.info(f"   Target Date: {target_draw_date}")
    logger.info("=" * 80)

    _emit_predict_stream(
        stream_queue,
        {
            "event": "start",
            "game_type": game_type,
            "game_name": game_name,
            "target_draw_date": target_draw_date,
        },
    )

    predictions: Dict[str, Any] = {}
    model_types = dict(ml_models())

    all_prev_rows = instantdb.get_predictions(game_type, limit=120)

    def _run_model(name: str, inst: Any) -> Tuple[str, List[int], float]:
        start_time = time.time()
        timeout_seconds = 120 if name == 'DRL' else 60
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(inst.predict, game_type)
            try:
                predicted_numbers = future.result(timeout=timeout_seconds)
            except concurrent.futures.TimeoutError:
                raise TimeoutError(f"{name} took longer than {timeout_seconds} seconds")
        elapsed = time.time() - start_time
        return name, predicted_numbers, elapsed

    total_models = len(model_types)
    parallel = bool(getattr(Config, 'PREDICT_PARALLEL', True))
    max_workers = min(len(model_types), int(getattr(Config, 'PREDICT_MAX_WORKERS', 6)))

    def _persist_core(model_name: str, predicted_numbers: List[int], elapsed: float, idx_log: int) -> None:
        print(f"\n[{idx_log}/{total_models}] Training/Predicting with {model_name}...")
        print(f"   ✅ {model_name} completed in {elapsed:.2f}s")
        print(f"   📊 Predicted numbers: {predicted_numbers}")
        logger.info(f"\n[{idx_log}/{total_models}] 🤖 Training/Predicting with {model_name}...")
        logger.info(f"   ✅ {model_name} completed in {elapsed:.2f}s")
        logger.info(f"   📊 Predicted numbers: {predicted_numbers}")

        prev_preds = _prev_preds_lists_from_rows(all_prev_rows, model_name)
        print(f"   💾 Creating NEW {model_name} prediction in database...")
        logger.info(f"   💾 Creating NEW {model_name} prediction in database (target_date: {target_draw_date})...")
        prediction_data = {
            'target_draw_date': target_draw_date,
            'model_type': model_name,
            'predicted_number_1': predicted_numbers[0],
            'predicted_number_2': predicted_numbers[1],
            'predicted_number_3': predicted_numbers[2],
            'predicted_number_4': predicted_numbers[3],
            'predicted_number_5': predicted_numbers[4],
            'predicted_number_6': predicted_numbers[5],
            'previous_prediction_1': prev_preds[0] if len(prev_preds) > 0 else None,
            'previous_prediction_2': prev_preds[1] if len(prev_preds) > 1 else None,
            'previous_prediction_3': prev_preds[2] if len(prev_preds) > 2 else None,
            'previous_prediction_4': prev_preds[3] if len(prev_preds) > 3 else None,
            'previous_prediction_5': prev_preds[4] if len(prev_preds) > 4 else None,
            'created_at': datetime.now().isoformat(),
        }
        if dry_run:
            new_prediction = {}
        else:
            new_prediction = instantdb.create_prediction(game_type, prediction_data)
        prediction_id = new_prediction.get('id', 'dry-run' if dry_run else 'unknown')
        print(f"   ✅ Created NEW prediction record with ID: {prediction_id}")
        logger.info(f"   ✅ Created NEW prediction record with ID: {prediction_id} (old predictions preserved)")
        predictions[model_name] = {
            'numbers': predicted_numbers,
            'previous_predictions': prev_preds[:5],
            'prediction_id': new_prediction.get('id'),
        }
        _emit_predict_stream(
            stream_queue,
            {
                "event": "model",
                "model": model_name,
                "elapsed_sec": round(elapsed, 3),
                "predictions": {model_name: predictions[model_name]},
            },
        )

    def _fail_core(model_name: str, err: str, idx_log: int) -> None:
        print(f"\n[{idx_log}/{total_models}] Training/Predicting with {model_name}...")
        print(f"   ❌ {model_name} FAILED: {err}")
        logger.error(f"\n[{idx_log}/{total_models}] 🤖 {model_name} FAILED: {err}")
        predictions[model_name] = {'error': err}
        _emit_predict_stream(
            stream_queue,
            {"event": "model", "model": model_name, "predictions": {model_name: {'error': err}}},
        )

    completion_counter = [0]

    def _next_idx() -> int:
        completion_counter[0] += 1
        return completion_counter[0]

    if parallel and max_workers > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_name = {
                executor.submit(_run_model, model_name, model_instance): model_name
                for model_name, model_instance in model_types.items()
            }
            for future in concurrent.futures.as_completed(future_to_name):
                model_name = future_to_name[future]
                idx_log = _next_idx()
                try:
                    name, nums, elapsed = future.result()
                except Exception as e:
                    _fail_core(model_name, str(e), idx_log)
                    continue
                _persist_core(name, nums, elapsed, idx_log)
    else:
        for model_name, model_instance in model_types.items():
            idx_log = _next_idx()
            try:
                name, nums, elapsed = _run_model(model_name, model_instance)
            except Exception as e:
                _fail_core(model_name, str(e), idx_log)
                continue
            _persist_core(name, nums, elapsed, idx_log)

    if dry_run:
        # Deterministic Miro fallback only: no LLM call, no route cache, no DB write.
        try:
            miro_numbers = [int(n) for n in deterministic_fallback_votes(predictions, game_type)]
            predictions["Miro"] = {"numbers": miro_numbers, "previous_predictions": [],
                                   "prediction_id": None, "jev_route": "code:vote (dry_run)"}
        except Exception as e:
            predictions["Miro"] = {"error": str(e)}
        _emit_predict_stream(stream_queue, {"event": "model", "model": "Miro", "predictions": {"Miro": predictions["Miro"]}})
    elif getattr(Config, "MIRO_STRATEGY_ENABLED", True):
        miro_label = "Miro"
        if Config.LLM_API_KEY:
            logger.info("Running Miro strategy via Jev route miro_pick…")
            try:
                # Jev: large model -> small model -> vote across the six models -> last good line.
                routed = _run_route_sync(
                    "miro_pick",
                    {"game_type": game_type},
                    {
                        "llm": lambda _p, model: run_miro_strategy_predict(game_type, predictions, model=model),
                        "code:vote": lambda _p: deterministic_fallback_votes(predictions, game_type),
                    },
                    cache_key=f"{game_type}|{target_draw_date}",
                )
                miro_numbers = [int(n) for n in routed.value]
                prev_preds = _prev_preds_lists_from_rows(all_prev_rows, miro_label)
                prediction_data = {
                    "target_draw_date": target_draw_date,
                    "model_type": miro_label,
                    "predicted_number_1": miro_numbers[0],
                    "predicted_number_2": miro_numbers[1],
                    "predicted_number_3": miro_numbers[2],
                    "predicted_number_4": miro_numbers[3],
                    "predicted_number_5": miro_numbers[4],
                    "predicted_number_6": miro_numbers[5],
                    "previous_prediction_1": prev_preds[0] if len(prev_preds) > 0 else None,
                    "previous_prediction_2": prev_preds[1] if len(prev_preds) > 1 else None,
                    "previous_prediction_3": prev_preds[2] if len(prev_preds) > 2 else None,
                    "previous_prediction_4": prev_preds[3] if len(prev_preds) > 3 else None,
                    "previous_prediction_5": prev_preds[4] if len(prev_preds) > 4 else None,
                    "created_at": datetime.now().isoformat(),
                }
                new_prediction = instantdb.create_prediction(game_type, prediction_data)
                predictions[miro_label] = {
                    "numbers": miro_numbers,
                    "previous_predictions": prev_preds[:5],
                    "prediction_id": new_prediction.get("id"),
                    "jev_route": routed.option,
                }
                logger.info("Miro prediction stored: %s", miro_numbers)
                _emit_predict_stream(
                    stream_queue,
                    {"event": "model", "model": miro_label, "predictions": {miro_label: predictions[miro_label]}},
                )
            except RouteFailed as e:
                logger.error("Miro: every Jev option failed: %s", e)
                predictions[miro_label] = {"error": "Miro is unavailable right now. The six model picks are complete."}
                _emit_predict_stream(
                    stream_queue,
                    {"event": "model", "model": miro_label, "predictions": {miro_label: predictions[miro_label]}},
                )
            except Exception as e:
                logger.exception("Miro strategy failed")
                predictions[miro_label] = {"error": str(e)}
                _emit_predict_stream(
                    stream_queue,
                    {"event": "model", "model": miro_label, "predictions": {miro_label: predictions[miro_label]}},
                )
        else:
            predictions[miro_label] = {
                "error": "LLM_API_KEY is not configured (required for Miro strategy)",
            }
            _emit_predict_stream(
                stream_queue,
                {"event": "model", "model": miro_label, "predictions": {miro_label: predictions[miro_label]}},
            )
    else:
        predictions["Miro"] = {
            "error": "Miro strategy is disabled (MIRO_STRATEGY_ENABLED=false)",
        }
        _emit_predict_stream(
            stream_queue,
            {"event": "model", "model": "Miro", "predictions": {"Miro": predictions["Miro"]}},
        )

    n_cards = len(predictions)
    print("\n" + "=" * 80)
    print(f"PREDICTION GENERATION COMPLETE!")
    print(f"   Successful: {sum(1 for p in predictions.values() if 'error' not in p)}/{n_cards}")
    print(f"   Failed: {sum(1 for p in predictions.values() if 'error' in p)}/{n_cards}")
    print("=" * 80)
    logger.info("\n" + "=" * 80)
    logger.info(f"🎉 PREDICTION GENERATION COMPLETE!")
    logger.info(f"   Successful: {sum(1 for p in predictions.values() if 'error' not in p)}/{n_cards}")
    logger.info(f"   Failed: {sum(1 for p in predictions.values() if 'error' in p)}/{n_cards}")
    logger.info("=" * 80)

    if dry_run:
        logger.info("dry_run: skipped accuracy auto-calculation and council")
    else:
        try:
            def run_auto_calculate():
                import asyncio as aio
                try:
                    aio.run(auto_calculate_accuracy_for_new_results(game_type))
                except Exception as e:
                    logger.warning(f"Background auto-calculation failed: {e}")

            thread = threading.Thread(target=run_auto_calculate)
            thread.daemon = True
            thread.start()
            logger.info(f"✅ Triggered background auto-calculation of accuracy for {game_type}")
        except Exception as e:
            logger.warning(f"Failed to trigger auto-calculation after prediction generation: {e}")

    council_report = None
    if include_council and not dry_run and Config.LLM_API_KEY and getattr(Config, "LLM_COUNCIL_ENABLED", True):
        try:
            routed = _run_route_sync(
                "council_report",
                {"game_type": game_type},
                {"llm": lambda _p, model: run_council_report(game_type, predictions, "", model=model)},
                cache_key=game_type,
            )
            council_report = None if routed.outcome == "pending" else routed.value
        except RouteFailed as e:
            logger.warning("Council report: every Jev option failed (non-critical): %s", e)
            council_report = {"error": "The summary is unavailable right now."}

    ts = datetime.now().isoformat()
    if stream_queue is not None:
        _emit_predict_stream(
            stream_queue,
            {
                "event": "done",
                "success": True,
                "game_type": game_type,
                "target_draw_date": target_draw_date,
                "predictions": predictions,
                "timestamp": ts,
                "council_report": council_report,
                "dry_run": dry_run,
            },
        )
        return None

    response_payload: Dict[str, Any] = {
        'success': True,
        'game_type': game_type,
        'target_draw_date': target_draw_date,
        'predictions': predictions,
        'timestamp': ts,
        'dry_run': dry_run,
    }
    if council_report is not None:
        response_payload['council_report'] = council_report
    return response_payload


@app.post("/api/predict/{game_type}")
async def generate_predictions(
    game_type: str = Path(..., description="Game type identifier"),
    include_council: bool = Query(False, description="Run LLM council after models (requires LLM_API_KEY)"),
    stream: bool = Query(False, description="Stream NDJSON (application/x-ndjson) as each model finishes"),
    dry_run: bool = Query(False, description="Run every model but write nothing (no predictions, accuracy, Miro LLM or council)"),
):
    """Get predictions from six core ML models, then optional Miro (LLM)."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")

    if stream:
        q: queue.Queue = queue.Queue()

        def worker():
            try:
                _prediction_pipeline(game_type, include_council, stream_queue=q, dry_run=dry_run)
            except Exception as e:
                logger.exception("Streaming prediction pipeline failed")
                q.put(json.dumps({"event": "error", "detail": str(e)}) + "\n")
            finally:
                q.put(None)

        threading.Thread(target=worker, daemon=True).start()

        async def ndjson_iter():
            while True:
                line = await asyncio.to_thread(q.get)
                if line is None:
                    break
                yield line

        return StreamingResponse(ndjson_iter(), media_type="application/x-ndjson")

    try:
        # In a worker thread: the models take minutes and must not block result reads or Jev syncs.
        out = await asyncio.to_thread(_prediction_pipeline, game_type, include_council, None, dry_run)
        return out
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ PREDICTION GENERATION FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/predict/{game_type}/council-report")
async def council_report(game_type: str, body: CouncilReportRequest = Body(...)):
    """LLM council summary + six-agent JSON (advisory)."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    if not Config.LLM_API_KEY:
        raise HTTPException(status_code=503, detail="LLM_API_KEY is not configured")

    preds = body.predictions
    if body.use_latest or not preds:
        preds = load_latest_predictions_for_council(game_type)
        if not preds:
            raise HTTPException(status_code=400, detail="No predictions found; run predict first or pass predictions")

    mem = build_memory_context_for_council(body.user_key)
    try:
        # Jev: large model -> small model -> last good report -> "Analysis coming soon".
        routed = await get_jev().router.run(
            "council_report",
            {"game_type": game_type},
            {"llm": lambda _p, model: run_council_report(game_type, preds, mem, model=model)},
            cache_key=game_type,
        )
    except RouteFailed as e:
        logger.warning("council-report: every Jev option failed: %s", e)
        raise HTTPException(status_code=503, detail="The summary is unavailable right now. Try again in a few minutes.")
    if routed.outcome == "pending":
        return {"success": True, "report": None, **routed.value}
    report = routed.value

    if body.user_key:
        try:
            summary_text = json.dumps(report.get("summary", {}), ensure_ascii=False)[:8000]
            upsert_user_memory(body.user_key, last_summary=summary_text)
        except Exception as e:
            logger.debug("Optional user_memory upsert failed: %s", e)

    return {"success": True, "report": report}


@app.get("/api/memory/user/{user_key:path}")
async def get_user_memory(user_key: str):
    rec = get_user_memory_record(user_key)
    return {"user_key": user_key, "record": rec}


@app.post("/api/memory/user")
async def post_user_memory(body: MemoryUpsertRequest):
    try:
        out = upsert_user_memory(
            body.user_key,
            pinned_games=body.pinned_games,
            preferences=body.preferences,
            last_summary=body.last_summary,
        )
        return {"success": True, **out}
    except Exception as e:
        logger.exception("user_memory upsert failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/graphs/{game_type}/cooccurrence")
async def graph_cooccurrence(
    game_type: str,
    limit_draws: Optional[int] = Query(
        None,
        ge=50,
        le=5000,
        description="How many recent draws to aggregate (default from GRAPH_AGG_LIMIT_DRAWS)",
    ),
):
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    try:
        return cooccurrence_edges(game_type, limit_draws=limit_draws)
    except Exception as e:
        logger.exception("cooccurrence graph failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/graphs/{game_type}/markov-edges")
async def graph_markov_edges(
    game_type: str,
    limit_draws: Optional[int] = Query(
        None,
        ge=50,
        le=5000,
        description="How many recent draws to aggregate (default from GRAPH_AGG_LIMIT_DRAWS)",
    ),
):
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    try:
        return markov_ball_transitions(game_type, limit_draws=limit_draws)
    except Exception as e:
        logger.exception("markov-edges graph failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/graphs/{game_type}/sankey")
async def graph_sankey(game_type: str, body: SankeyRequest):
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    try:
        return sankey_hot_model_votes(game_type, body.predictions)
    except Exception as e:
        logger.exception("sankey graph failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/predictions/{game_type}")
async def get_predictions(
    game_type: str = Path(..., description="Game type identifier"),
    limit: int = Query(10, ge=1, le=100, description="Number of predictions to return")
):
    """Get stored predictions for a game."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    
    predictions = instantdb.get_predictions(game_type, limit=limit)
    
    predictions_data = []
    for pred in predictions:
        prev_preds = []
        for prev_pred_key in ['previous_prediction_1', 'previous_prediction_2',
                              'previous_prediction_3', 'previous_prediction_4',
                              'previous_prediction_5']:
            prev_pred = pred.get(prev_pred_key)
            if prev_pred:
                try:
                    # Parse JSON if stored as string
                    if isinstance(prev_pred, str):
                        prev_preds.append(json.loads(prev_pred))
                    else:
                        prev_preds.append(prev_pred)
                except:
                    pass
        
        predictions_data.append({
            'id': pred.get('id'),
            'model_type': pred.get('model_type'),
            'target_draw_date': pred.get('target_draw_date'),
            'numbers': [
                pred.get('predicted_number_1'), pred.get('predicted_number_2'), pred.get('predicted_number_3'),
                pred.get('predicted_number_4'), pred.get('predicted_number_5'), pred.get('predicted_number_6')
            ],
            'previous_predictions': prev_preds,
            'created_at': pred.get('created_at')
        })
    
    return {
        'predictions': predictions_data
    }

@app.post("/api/predictions/{prediction_id}/calculate-accuracy")
async def calculate_accuracy(
    prediction_id: str = Path(..., description="Prediction ID"),
    request: CalculateAccuracyRequest = Body(...)
):
    """Calculate and store error distance when actual results are available."""
    result_id = request.result_id
    game_type = request.game_type
    
    if not result_id or not game_type:
        raise HTTPException(status_code=400, detail="Missing result_id or game_type")
    
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    
    try:
        # Get prediction and result from InstantDB
        predictions = instantdb.get_predictions(game_type, limit=1000)
        prediction = next((p for p in predictions if p.get('id') == prediction_id), None)
        
        results = instantdb.get_results(game_type, limit=1000)
        result = next((r for r in results if r.get('id') == result_id), None)
        
        if not prediction or not result:
            raise HTTPException(status_code=404, detail="Prediction or result not found")
        
        predicted = [
            prediction.get('predicted_number_1'), prediction.get('predicted_number_2'),
            prediction.get('predicted_number_3'), prediction.get('predicted_number_4'),
            prediction.get('predicted_number_5'), prediction.get('predicted_number_6')
        ]
        
        actual = [
            result.get('number_1'), result.get('number_2'), result.get('number_3'),
            result.get('number_4'), result.get('number_5'), result.get('number_6')
        ]
        
        # Calculate metrics
        metrics = calculate_all_metrics(predicted, actual)
        # Convert numpy types to native Python types for JSON serialization
        metrics_clean = convert_to_python_types(metrics)
        
        # Store accuracy in InstantDB
        accuracy_data = {
            'prediction_id': prediction_id,
            'result_id': result_id,
            'error_distance': float(metrics_clean.get('error_distance')),
            'numbers_matched': int(metrics_clean.get('numbers_matched')),
            'distance_metrics': metrics_clean,
            'calculated_at': datetime.now().isoformat()
        }
        
        instantdb.create_prediction_accuracy(game_type, accuracy_data)
        
        # Trigger DRL learning from stored accuracy records if this is a DRL prediction
        if prediction.get('model_type') == 'DRL':
            try:
                # Get recent accuracy records for this game (DRL predictions only)
                accuracy_records = instantdb.get_prediction_accuracy(game_type)
                
                # Filter for DRL predictions
                predictions_all = instantdb.get_predictions(game_type, limit=1000)
                drl_prediction_ids = {p.get('id') for p in predictions_all if p.get('model_type') == 'DRL'}
                drl_accuracy = [acc for acc in accuracy_records if acc.get('prediction_id') in drl_prediction_ids]
                
                # Update DRL agent with new feedback
                if len(drl_accuracy) >= 5:  # Only update if we have enough data
                    ml_models()['DRL'].learn_from_accuracy_records(game_type, drl_accuracy, instantdb)
                    logger.info(f"DRL agent updated with accuracy feedback for {game_type}")
            except Exception as e:
                logger.warning(f"Failed to update DRL with accuracy (non-critical): {e}")
        
        return {
            'success': True,
            'metrics': metrics
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/predictions/{game_type}/accuracy")
async def get_prediction_accuracy(
    game_type: str = Path(..., description="Game type identifier"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return")
):
    """Get prediction accuracy metrics and error distance analysis."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")
    
    accuracy_records = instantdb.get_prediction_accuracy(game_type)
    
    # Limit results
    accuracy_records = accuracy_records[:limit]
    
    accuracy_data = []
    for record in accuracy_records:
        distance_metrics = record.get('distance_metrics')
        if isinstance(distance_metrics, str):
            try:
                distance_metrics = json.loads(distance_metrics)
            except:
                distance_metrics = {}
        
        accuracy_data.append({
            'id': record.get('id'),
            'prediction_id': record.get('prediction_id'),
            'result_id': record.get('result_id'),
            'error_distance': record.get('error_distance'),
            'numbers_matched': record.get('numbers_matched'),
            'distance_metrics': distance_metrics,
            'calculated_at': record.get('calculated_at')
        })
    
    return {
        'accuracy_records': accuracy_data
    }

@app.get("/api/stats/{game_type}")
async def get_statistics(game_type: str = Path(..., description="Game type identifier")):
    """Get frequency statistics for a game."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")

    def _compute() -> Dict[str, Any]:
        cap = int(getattr(Config, "STATS_RESULTS_LIMIT", 5000))
        all_results = instantdb.get_results(
            game_type, limit=cap, offset=0, order_by='draw_date.desc'
        )
        hot_numbers = get_hot_numbers(game_type, top_n=20, preloaded_results=all_results)
        cold_numbers = get_cold_numbers(game_type, bottom_n=20, preloaded_results=all_results)
        overdue_numbers = get_overdue_numbers(game_type, preloaded_results=all_results)
        total_draws = len(all_results)

        date_range = None
        if all_results:
            dates = [r.get('draw_date') for r in all_results if r.get('draw_date')]
            if dates:
                date_range = {
                    'start': min(dates),
                    'end': max(dates)
                }

        jackpots = [float(r.get('jackpot')) for r in all_results if r.get('jackpot')]
        avg_jackpot = None
        if jackpots:
            avg_jackpot = sum(jackpots) / len(jackpots)

        return {
            'hot_numbers': [{'number': num, 'frequency': freq} for num, freq in hot_numbers],
            'cold_numbers': [{'number': num, 'frequency': freq} for num, freq in cold_numbers],
            'overdue_numbers': [{'number': num, 'days_since': days} for num, days in overdue_numbers[:20]],
            'total_draws': total_draws,
            'date_range': date_range,
            'average_jackpot': avg_jackpot
        }

    try:
        ttl = float(getattr(Config, "STATS_API_CACHE_TTL_SEC", 90))
        return get_or_set(_stats_api_cache, ttl, game_type, _compute)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/stats/{game_type}/gaussian")
async def get_gaussian_distribution(game_type: str = Path(..., description="Game type identifier")):
    """Get Gaussian distribution analysis of winning numbers."""
    if game_type not in Config.GAMES:
        raise HTTPException(status_code=400, detail="Invalid game type")

    def _compute() -> Dict[str, Any]:
        cap = int(getattr(Config, "STATS_RESULTS_LIMIT", 5000))
        all_results = instantdb.get_results(game_type, limit=cap, offset=0, order_by='draw_date.asc')

        distribution_data = []
        for result in all_results:
            numbers = [
                result.get('number_1'), result.get('number_2'), result.get('number_3'),
                result.get('number_4'), result.get('number_5'), result.get('number_6')
            ]

            numbers = [n for n in numbers if n is not None]

            if len(numbers) == 6:
                numbers_sum = sum(numbers)
                numbers_product = 1
                for num in numbers:
                    numbers_product *= num

                distribution_data.append({
                    'sum': numbers_sum,
                    'product': numbers_product,
                    'draw_date': result.get('draw_date'),
                    'numbers': numbers,
                    'winners': result.get('winners', 0),
                    'jackpot': result.get('jackpot', 0)
                })
        
        # Calculate statistics for Gaussian curve
        if distribution_data:
            sums = [d['sum'] for d in distribution_data]
            products = [d['product'] for d in distribution_data]
            
            import numpy as np
            
            # Calculate mean and std for sum
            sum_mean = np.mean(sums)
            sum_std = np.std(sums)
            
            # Calculate mean and std for product (use log scale due to large values)
            log_products = [np.log(p) if p > 0 else 0 for p in products]
            product_mean = np.mean(products)
            product_std = np.std(products)
            log_product_mean = np.mean(log_products)
            log_product_std = np.std(log_products)
            
            return {
                'distribution_data': distribution_data,
                'statistics': {
                    'sum': {
                        'mean': float(sum_mean),
                        'std': float(sum_std),
                        'min': min(sums),
                        'max': max(sums),
                        'count': len(sums)
                    },
                    'product': {
                        'mean': float(product_mean),
                        'std': float(product_std),
                        'min': min(products),
                        'max': max(products),
                        'log_mean': float(log_product_mean),
                        'log_std': float(log_product_std),
                        'count': len(products)
                    }
                }
            }
        
        return {
            'distribution_data': [],
            'statistics': None
        }

    try:
        ttl = float(getattr(Config, "STATS_API_CACHE_TTL_SEC", 90))
        return get_or_set(_gaussian_api_cache, ttl, game_type, _compute)
    except Exception as e:
        logger.error(f"Error calculating Gaussian distribution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        'status': 'healthy',
        'database': 'InstantDB',
        'timestamp': datetime.now().isoformat()
    }

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=5000,
        reload=Config.DEBUG
    )
