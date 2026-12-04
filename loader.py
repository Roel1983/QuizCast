"""
loader.py
Loads and normalizes quiz_items.json, participants.json, config.json, and playbook.json.
"""
import copy
import json
import os
from state import quiz_state, DEFAULT_GAMEPLAY_SETTINGS, GAMEPLAY_MODES


def _read_json(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalize_round_limit(val):
    if val is None or val == "" or val == "unlimited":
        return None
    try:
        n = int(val)
        return n if n > 0 else None
    except (ValueError, TypeError):
        return None


def load_config(filepath):
    data = _read_json(filepath)
    raw_gp = data.get("gameplay_settings", {})
    gp_settings = {}
    for mode in GAMEPLAY_MODES:
        base = copy.deepcopy(DEFAULT_GAMEPLAY_SETTINGS[mode])
        override = raw_gp.get(mode, {})
        base["round_limit"] = _normalize_round_limit(override.get("round_limit", base.get("round_limit")))
        base["max_players"] = max(1, int(override.get("max_players", base.get("max_players", 4))))
        base["timer_enabled"] = bool(override.get("timer_enabled", base.get("timer_enabled", True)))
        base["timer_seconds"] = max(1, int(override.get("timer_seconds", base.get("timer_seconds", 30))))
        base["w_pair_score_delta"] = float(override.get("w_pair_score_delta", base.get("w_pair_score_delta", 0.0)))
        stages = override.get("stages")
        base["stages"] = stages if isinstance(stages, list) else base.get("stages", [])
        gp_settings[mode] = base

    quiz_state.config = {
        "idle_background": data.get("idle_background"),
        "scoreboard_background": data.get("scoreboard_background"),
        "intro_images": {
            "write_down": data.get("intro_images", {}).get("write_down"),
            "one_to_one": data.get("intro_images", {}).get("one_to_one"),
            "single": data.get("intro_images", {}).get("single"),
            "group": data.get("intro_images", {}).get("group")
        },
        "gameplay_settings": gp_settings
    }
    quiz_state.touch()


def load_playbook(filepath):
    raw_steps = _read_json(filepath)
    normalized = []
    for idx, entry in enumerate(raw_steps):
        action = entry.get("action", "idle")
        step = {
            "id": entry.get("id") or f"step_{idx + 1}",
            "label": entry.get("label") or f"Step {idx + 1}",
            "action": action,
            "rounds": _normalize_round_limit(entry.get("rounds")) if "rounds" in entry else None,
            "has_rounds_preset": "rounds" in entry,
            "max_players": max(1, int(entry["max_players"])) if "max_players" in entry and entry["max_players"] is not None else None,
            "timer_enabled": bool(entry["timer_enabled"]) if "timer_enabled" in entry and entry["timer_enabled"] is not None else None,
            "timer_seconds": max(1, int(entry["timer_seconds"])) if "timer_seconds" in entry and entry["timer_seconds"] is not None else None
        }
        normalized.append(step)
    quiz_state.playbook = normalized
    quiz_state.active_playbook_id = None
    quiz_state.visited_playbook_ids = []
    quiz_state.touch()


def load_items(filepath):
    raw_items = _read_json(filepath)
    normalized = []
    for idx, entry in enumerate(raw_items):
        normalized.append({
            "id": entry.get("id") or f"item_{idx + 1:02d}",
            "image": entry.get("image", ""),
            "answer": entry.get("answer", os.path.basename(entry.get("image", ""))),
            "hint": entry.get("hint", ""),
            "category": entry.get("category", ""),
            "used": bool(entry.get("used", False))
        })
    quiz_state.items = normalized
    quiz_state.current_item = None
    quiz_state.touch()


def load_participants(filepath):
    raw_players = _read_json(filepath)
    normalized = []
    for idx, entry in enumerate(raw_players):
        name = entry if isinstance(entry, str) else entry.get("name", f"Player {idx + 1}")
        normalized.append({
            "id": f"p_{idx + 1}",
            "name": name,
            "available": True,
            "score": 0,
            "stats": {m: 0 for m in GAMEPLAY_MODES},
            "round_stats": {m: 0 for m in GAMEPLAY_MODES},
            "recency": {
                "last_game_play_cnt": -1,
                "last_round_cnt": -1,
                "last_mode_gp_cnt": {m: -1 for m in GAMEPLAY_MODES},
                "last_mode_round_cnt": {m: -1 for m in GAMEPLAY_MODES}
            }
        })
    quiz_state.participants = normalized
    quiz_state.selected_player_ids = []
    quiz_state.touch()


def load_initial_data(base_dir):
    quiz_state.base_dir = base_dir
    data_dir = os.path.join(base_dir, "data")

    config_path = os.path.join(data_dir, "config.json")
    playbook_path = os.path.join(data_dir, "playbook.json")
    items_path = os.path.join(data_dir, "quiz_items.json")
    participants_path = os.path.join(data_dir, "participants.json")

    if os.path.exists(config_path):
        load_config(config_path)
    if os.path.exists(playbook_path):
        load_playbook(playbook_path)
    if os.path.exists(items_path):
        load_items(items_path)
    if os.path.exists(participants_path):
        load_participants(participants_path)
