"""
state.py
Central in-memory state container shared across routes and logic modules.
"""
import time

GAMEPLAY_LABELS = {
    "write_down": "Write Down Round",
    "one_to_one": "1 to 1",
    "single": "Single Person",
    "group": "Group Round"
}

class QuizState:
    def __init__(self):
        self.base_dir = ""
        self.config = {
            "idle_background": None,
            "scoreboard_background": None,
            "intro_images": {
                "write_down": None,
                "one_to_one": None,
                "single": None,
                "group": None
            }
        }
        self.items = []          # List of dicts: {id, image, answer, hint, category, used}
        self.participants = []   # List of dicts: {id, name, available, score, stats}

        # Round parameters
        self.params = {
            "show_timer": True,
            "timer_seconds": 30,
            "max_players": 4
        }

        # Active TV / stage state
        self.view = "idle"               # "idle" | "intro" | "puzzle" | "scoreboard"
        self.active_gameplay = None      # "write_down" | "one_to_one" | "single" | "group" | None
        self.selected_player_ids = []    # List of participant IDs playing current gameplay
        self.current_item = None         # Active quiz item dict or None
        self.timer_started_at = None     # Epoch timestamp when current image started
        self.last_updated = time.time()

    def touch(self):
        """Marks state as updated so SSE pushes changes to the TV screen."""
        self.last_updated = time.time()

    def get_selected_players(self):
        id_set = set(self.selected_player_ids)
        return [p for p in self.participants if p["id"] in id_set]

    def to_tv_payload(self):
        """Returns a sanitized dictionary containing only what the TV needs."""
        intro_image = None
        if self.active_gameplay:
            intro_image = self.config.get("intro_images", {}).get(self.active_gameplay)

        return {
            "view": self.view,
            "active_gameplay": self.active_gameplay,
            "gameplay_label": GAMEPLAY_LABELS.get(self.active_gameplay, ""),
            "intro_image": intro_image,
            "idle_background": self.config.get("idle_background"),
            "scoreboard_background": self.config.get("scoreboard_background"),
            "selected_players": [p["name"] for p in self.get_selected_players()],
            "current_image": self.current_item["image"] if self.current_item else None,
            "show_timer": self.params["show_timer"],
            "timer_seconds": self.params["timer_seconds"],
            "timer_started_at": self.timer_started_at,
            "scoreboard": sorted(
                [{"name": p["name"], "score": p["score"]} for p in self.participants],
                key=lambda x: (-x["score"], x["name"].lower())
            ),
            "timestamp": self.last_updated
        }

    def to_gm_payload(self):
        """Returns full state for the Game Master interface."""
        unused_count = sum(1 for item in self.items if not item["used"])
        return {
            "view": self.view,
            "active_gameplay": self.active_gameplay,
            "gameplay_label": GAMEPLAY_LABELS.get(self.active_gameplay, ""),
            "selected_player_ids": self.selected_player_ids,
            "current_item": self.current_item,
            "items": self.items,
            "unused_count": unused_count,
            "total_items": len(self.items),
            "participants": self.participants,
            "params": self.params,
            "config": self.config
        }

quiz_state = QuizState()