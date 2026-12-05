"""
pool.py
Handles random selection from unused quiz items and manual pool overrides.
"""
import random
import time
from state import quiz_state


def draw_next_image(ignore_limit_once=False, set_unlimited=False):
    """
    Selects a random unused image, marks it used, updates round counters,
    and activates puzzle view.
    """
    if set_unlimited:
        quiz_state.gameplay_round_limit = None

    limit = quiz_state.gameplay_round_limit
    if not ignore_limit_once and limit is not None and quiz_state.gameplay_rounds_played >= limit:
        return {"limit_reached": True, "rounds_played": quiz_state.gameplay_rounds_played, "round_limit": limit}

    unused = [item for item in quiz_state.items if not item["used"]]
    if not unused:
        return {"error": "No unused images left in pool!"}

    chosen = random.choice(unused)
    chosen["used"] = True

    quiz_state.round_cnt += 1
    quiz_state.gameplay_rounds_played += 1

    # Advance tie-breaker point step on each Next Image round (9 -> 8 -> 7 ... >= 1)
    if quiz_state.active_gameplay == "tie_breaker" and quiz_state.gameplay_rounds_played > 1:
        quiz_state.tie_breaker_step_points = max(1, 10 - quiz_state.gameplay_rounds_played)

    active_mode = quiz_state.active_gameplay
    selected_set = set(quiz_state.selected_player_ids)
    for p in quiz_state.participants:
        if p["id"] in selected_set:
            p["recency"]["last_round_cnt"] = quiz_state.round_cnt
            if active_mode:
                p["round_stats"][active_mode] = p["round_stats"].get(active_mode, 0) + 1
                p["recency"]["last_mode_round_cnt"][active_mode] = quiz_state.round_cnt

    quiz_state.current_item = chosen
    quiz_state.view = "puzzle"
    quiz_state.timer_started_at = time.time()
    quiz_state.timer_stopped_at = None
    quiz_state.timer_paused_elapsed = 0.0
    quiz_state.timer_is_stopped = False
    quiz_state.touch()
    return {"item": chosen}


def set_item_used(item_id, used):
    """Manually marks a specific quiz item as used or unused."""
    for item in quiz_state.items:
        if item["id"] == item_id:
            item["used"] = bool(used)
            quiz_state.touch()
            return True
    return False


def reset_all_items():
    """Resets all quiz items back to unused."""
    for item in quiz_state.items:
        item["used"] = False
    quiz_state.touch()