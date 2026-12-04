"""
pool.py
Handles random selection from unused quiz items and manual pool overrides.
"""
import random
import time
from state import quiz_state

def draw_next_image():
    """Selects a random unused image, marks it used, and activates puzzle view."""
    unused = [item for item in quiz_state.items if not item["used"]]
    if not unused:
        return None

    chosen = random.choice(unused)
    chosen["used"] = True
    quiz_state.current_item = chosen
    quiz_state.view = "puzzle"
    quiz_state.timer_started_at = time.time()
    quiz_state.touch()
    return chosen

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