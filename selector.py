"""
selector.py
Implements multi-stage weighted scoring and participant/pair/tie-breaker selection
across all QuizCast gameplays.
"""
import random
from state import quiz_state


def _compute_participant_stage_scores(gameplay):
    """
    Computes stage scores for all participants for the specified gameplay.
    Returns a dict mapping participant_id -> list of stage floats.
    """
    cfg = quiz_state.get_gameplay_config(gameplay)
    stages = cfg.get("stages", [])
    enriched = quiz_state._enriched_participants()

    scores_by_id = {}
    for p in enriched:
        pid = p["id"]
        stage_vals = []
        for stg in stages:
            val = 0.0
            val += p["gp_recency"] * float(stg.get("w_gp_recency", 0.0))
            val += p["round_recency"] * float(stg.get("w_round_recency", 0.0))
            val += p["mode_gp_recency"].get(gameplay, 0) * float(stg.get("w_mode_gp_recency", 0.0))
            val += p["mode_round_recency"].get(gameplay, 0) * float(stg.get("w_mode_round_recency", 0.0))
            val += p["never_played_any"] * float(stg.get("w_never_played_any", 0.0))
            val += p["never_played_mode"].get(gameplay, 0) * float(stg.get("w_never_played_mode", 0.0))
            val += p["total_round_diff"] * float(stg.get("w_total_round_diff", 0.0))
            val += p["mode_round_diff"].get(gameplay, 0) * float(stg.get("w_mode_round_diff", 0.0))
            val += p["total_gp_diff"] * float(stg.get("w_total_gp_diff", 0.0))
            val += p["mode_gp_diff"].get(gameplay, 0) * float(stg.get("w_mode_gp_diff", 0.0))

            w_rand_add = float(stg.get("w_random_add", 0.0))
            if w_rand_add > 0:
                val += random.uniform(0.0, w_rand_add)

            mult_min_raw = float(stg.get("w_random_mult_min", 1.0))
            mult_max_raw = float(stg.get("w_random_mult_max", 1.0))
            mult_min = max(1.0, mult_min_raw)
            mult_max = max(mult_min, mult_max_raw)
            if mult_max > 1.0 or mult_min > 1.0:
                val *= random.uniform(mult_min, mult_max)

            stage_vals.append(round(val, 4))
        scores_by_id[pid] = stage_vals

    return scores_by_id


def _select_tie_breaker_candidates(available):
    """
    Finds the highest score tier among available participants that contains
    2 or more players and returns all their IDs. Returns [] if no tie exists.
    """
    if len(available) < 2:
        return []

    by_score = {}
    for p in available:
        by_score.setdefault(p.get("score", 0), []).append(p["id"])

    for sc in sorted(by_score.keys(), reverse=True):
        ids = by_score[sc]
        if len(ids) >= 2:
            return ids

    return []


def _select_one_to_one_pair(available, scores_by_id, cfg):
    """
    1. Builds eligible pool from Stage 1 (highest S1 tier; if only 1 player, adds next highest S1 tier).
    2. Selects the two highest-scoring players as a pair and the two lowest-scoring players as a pair.
    3. Ranks candidate pairs by remaining stages (sum of members' S2+ scores) + w_pair_score_delta * |score_a - score_b|.
    4. Breaks ties or empty remaining stages randomly.
    """
    if not available:
        return []
    if len(available) == 1:
        return [available[0]["id"]]

    def s1(p):
        st = scores_by_id.get(p["id"], [])
        return st[0] if len(st) > 0 else 0.0

    tiers = {}
    for p in available:
        k = s1(p)
        tiers.setdefault(k, []).append(p)

    sorted_tier_keys = sorted(tiers.keys(), reverse=True)
    pool = list(tiers[sorted_tier_keys[0]])
    if len(pool) < 2 and len(sorted_tier_keys) > 1:
        pool.extend(tiers[sorted_tier_keys[1]])

    if len(pool) < 2:
        others = [p for p in available if p not in pool]
        pool.extend(others[: max(0, 2 - len(pool))])

    by_score_desc = sorted(pool, key=lambda p: (p["score"], random.random()), reverse=True)
    by_score_asc = sorted(pool, key=lambda p: (p["score"], -random.random()))

    candidate_pairs = []
    if len(by_score_desc) >= 2:
        candidate_pairs.append((by_score_desc[0], by_score_desc[1]))
    if len(by_score_asc) >= 2:
        candidate_pairs.append((by_score_asc[0], by_score_asc[1]))

    if not candidate_pairs:
        return [p["id"] for p in pool[:2]]

    stages = cfg.get("stages", [])
    num_stages = len(stages)
    w_delta = float(cfg.get("w_pair_score_delta", 0.0))

    scored_pairs = []
    for a, b in candidate_pairs:
        sa = scores_by_id.get(a["id"], [])
        sb = scores_by_id.get(b["id"], [])
        rem_tuple = []
        for idx in range(1, num_stages):
            va = sa[idx] if idx < len(sa) else 0.0
            vb = sb[idx] if idx < len(sb) else 0.0
            rem_tuple.append(round(va + vb, 4))
        delta_term = round(w_delta * abs(a["score"] - b["score"]), 4)
        scored_pairs.append((tuple(rem_tuple), delta_term, random.random(), [a["id"], b["id"]]))

    scored_pairs.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return scored_pairs[0][3]


def evaluate_gameplay_proposal(gameplay, max_players_override=None):
    """
    Returns dict with:
      - proposed_ids: list of selected participant IDs
      - stage_scores: dict mapping participant_id -> list of floats
    """
    scores_by_id = _compute_participant_stage_scores(gameplay)
    available = [p for p in quiz_state.participants if p["available"]]
    if not available:
        return {"proposed_ids": [], "stage_scores": scores_by_id}

    if gameplay == "tie_breaker":
        return {"proposed_ids": _select_tie_breaker_candidates(available), "stage_scores": scores_by_id}

    cfg = quiz_state.get_gameplay_config(gameplay)
    if max_players_override is not None:
        max_players = max(1, int(max_players_override))
    elif "max_players" in cfg:
        max_players = max(1, int(cfg["max_players"]))
    else:
        max_players = max(1, int(quiz_state.params.get("max_players", 4)))

    if gameplay == "one_to_one":
        chosen_ids = _select_one_to_one_pair(available, scores_by_id, cfg)
        return {"proposed_ids": chosen_ids, "stage_scores": scores_by_id}

    ranked = sorted(
        available,
        key=lambda p: (tuple(scores_by_id.get(p["id"], [])), random.random()),
        reverse=True
    )

    if gameplay == "single":
        return {"proposed_ids": [ranked[0]["id"]], "stage_scores": scores_by_id}

    count = min(max_players, len(ranked))
    return {"proposed_ids": [p["id"] for p in ranked[:count]], "stage_scores": scores_by_id}


def select_players_for_gameplay(gameplay, max_players_override=None):
    return evaluate_gameplay_proposal(gameplay, max_players_override)["proposed_ids"]