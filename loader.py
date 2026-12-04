"""
loader.py
Loads and normalizes quiz_items.json, participants.json, and config.json.
"""
import json
import os
from state import quiz_state

def _read_json(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)

def load_config(filepath):
    data = _read_json(filepath)
    quiz_state.config = {
        "idle_background": data.get("idle_background"),
        "scoreboard_background": data.get("scoreboard_background"),
        "intro_images": {
            "write_down": data.get("intro_images", {}).get("write_down"),
            "one_to_one": data.get("intro_images", {}).get("one_to_one"),
            "single": data.get("intro_images", {}).get("single"),
            "group": data.get("intro_images", {}).get("group")
        }
    }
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
            "stats": {
                "write_down": 0,
                "one_to_one": 0,
                "single": 0,
                "group": 0
            }
        })
    quiz_state.participants = normalized
    quiz_state.selected_player_ids = []
    quiz_state.touch()

def load_initial_data(base_dir):
    quiz_state.base_dir = base_dir
    data_dir = os.path.join(base_dir, "data")

    config_path = os.path.join(data_dir, "config.json")
    items_path = os.path.join(data_dir, "quiz_items.json")
    participants_path = os.path.join(data_dir, "participants.json")

    if os.path.exists(config_path):
        load_config(config_path)
    if os.path.exists(items_path):
        load_items(items_path)
    if os.path.exists(participants_path):
        load_participants(participants_path)