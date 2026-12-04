"""
selector.py
Implements participant auto-selection rules for all 4 QuizCast gameplays.
"""
import itertools
import random
from state import quiz_state

def _lowest_count_pool(gameplay):
    """
    Filters to available participants and returns only those sharing
    the exact minimum play count for the specified gameplay.
    """
    available = [p for p in quiz_state.participants if p["available"]]
    if not available:
        return []

    min_count = min(p["stats"].get(gameplay, 0) for p in available)
    return [p for p in available if p["stats"].get(gameplay, 0) == min_count]

def select_players_for_gameplay(gameplay):
    """Returns a list of proposed participant IDs for the given gameplay."""
    pool = _lowest_count_pool(gameplay)
    if not pool:
        return []

    max_players = max(1, int(quiz_state.params.get("max_players", 4)))

    if gameplay in ("write_down", "group"):
        count = min(max_players, len(pool))
        chosen = random.sample(pool, count)
        return [p["id"] for p in chosen]

    if gameplay == "single":
        chosen = random.choice(pool)
        return [chosen["id"]]

    if gameplay == "one_to_one":
        if len(pool) < 2:
            return [p["id"] for p in pool]

        pairs = list(itertools.combinations(pool, 2))
        min_diff = min(abs(a["score"] - b["score"]) for a, b in pairs)
        closest_pairs = [
            pair for pair in pairs
            if abs(pair[0]["score"] - pair[1]["score"]) == min_diff
        ]
        chosen_pair = random.choice(closest_pairs)
        return [chosen_pair[0]["id"], chosen_pair[1]["id"]]

    return []