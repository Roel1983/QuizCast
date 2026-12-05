"""
state.py
Central in-memory state container shared across routes and logic modules.
"""
import copy
import time

GAMEPLAY_MODES = ("write_down", "one_to_one", "single", "group", "tie_breaker")

GAMEPLAY_LABELS = {
    "write_down": "Write Down Round",
    "one_to_one": "1 to 1",
    "single": "Single Person",
    "group": "Group Round",
    "tie_breaker": "Tie Breaker"
}

DEFAULT_GAMEPLAY_SETTINGS = {
    "write_down": {
        "round_limit": 4,
        "max_players": 4,
        "timer_enabled": True,
        "timer_seconds": 30,
        "w_pair_score_delta": 0.0,
        "stages": []
    },
    "one_to_one": {
        "round_limit": 3,
        "max_players": 2,
        "timer_enabled": True,
        "timer_seconds": 25,
        "w_pair_score_delta": -2.5,
        "stages": []
    },
    "single": {
        "round_limit": 4,
        "max_players": 1,
        "timer_enabled": True,
        "timer_seconds": 25,
        "w_pair_score_delta": 0.0,
        "stages": []
    },
    "group": {
        "round_limit": 4,
        "max_players": 4,
        "timer_enabled": True,
        "timer_seconds": 35,
        "w_pair_score_delta": 0.0,
        "stages": []
    },
    "tie_breaker": {
        "round_limit": None,
        "max_players": 8,
        "timer_enabled": True,
        "timer_seconds": 20,
        "w_pair_score_delta": 0.0,
        "stages": []
    }
}


def _format_names_and(names):
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _build_scoreboard_groups(participants):
    sorted_players = sorted(
        participants,
        key=lambda p: (-p.get("score", 0), p.get("name", "").lower())
    )
    groups = []
    rank = 0
    prev_score = None
    for p in sorted_players:
        sc = p.get("score", 0)
        if prev_score is None or sc != prev_score:
            rank += 1
            prev_score = sc
            groups.append({
                "rank": rank,
                "score": sc,
                "names": [p["name"]]
            })
        else:
            groups[-1]["names"].append(p["name"])

    for g in groups:
        g["label"] = _format_names_and(g["names"])
    return groups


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
                "group": None,
                "tie_breaker": None
            },
            "gameplay_settings": copy.deepcopy(DEFAULT_GAMEPLAY_SETTINGS)
        }
        self.playbook = []
        self.active_playbook_id = None
        self.visited_playbook_ids = []

        self.items = []          # List of dicts: {id, image, answer, hint, category, used}
        self.participants = []   # List of dicts: {id, name, available, score, stats, round_stats, recency}

        # Global counters reset at app launch
        self.game_play_cnt = 0
        self.round_cnt = 0

        # Active gameplay block round tracking
        self.gameplay_rounds_played = 0
        self.gameplay_round_limit = None  # int or None (unlimited)

        # Tie-breaker point step (9 on round 1, 8 on round 2, ..., min 1)
        self.tie_breaker_step_points = 9

        # Round parameters
        self.params = {
            "show_timer": True,
            "timer_seconds": 30,
            "max_players": 4
        }

        # Active TV / stage state
        self.view = "idle"               # "idle" | "intro" | "puzzle" | "scoreboard"
        self.active_gameplay = None      # "write_down" | "one_to_one" | "single" | "group" | "tie_breaker" | None
        self.selected_player_ids = []    # List of participant IDs playing current gameplay
        self.current_item = None         # Active quiz item dict or None
        self.timer_started_at = None     # Epoch timestamp when current image started
        self.timer_stopped_at = None     # Epoch timestamp when timer was halted in place
        self.timer_paused_elapsed = 0.0  # Accumulated elapsed seconds before stop
        self.timer_is_stopped = False    # True when halted in place on TV
        self.last_updated = time.time()

    def touch(self):
        """Marks state as updated so SSE pushes changes to the TV screen."""
        self.last_updated = time.time()

    def get_selected_players(self):
        id_set = set(self.selected_player_ids)
        return [p for p in self.participants if p["id"] in id_set]

    def get_score_step_for_player(self, pid):
        """
        Returns integer point delta for +/- clicks:
        During an active tie_breaker game for a selected player, returns
        tie_breaker_step_points (9, 8, 7...); otherwise returns 10.
        """
        if self.active_gameplay == "tie_breaker" and pid in set(self.selected_player_ids):
            return max(1, int(self.tie_breaker_step_points))
        return 10

    def get_gameplay_config(self, gameplay):
        cfg = self.config.get("gameplay_settings", {}).get(gameplay)
        if cfg:
            return cfg
        return DEFAULT_GAMEPLAY_SETTINGS.get(gameplay, {
            "round_limit": None,
            "max_players": self.params.get("max_players", 4),
            "timer_enabled": self.params.get("show_timer", True),
            "timer_seconds": self.params.get("timer_seconds", 30),
            "w_pair_score_delta": 0.0,
            "stages": []
        })

    def _enriched_participants(self):
        max_total_rounds = max(
            (sum(p.get("round_stats", {}).values()) for p in self.participants),
            default=0
        )
        max_total_gp = max(
            (sum(p.get("stats", {}).values()) for p in self.participants),
            default=0
        )
        max_mode_rounds = {}
        max_mode_gp = {}
        for mode in GAMEPLAY_MODES:
            max_mode_rounds[mode] = max(
                (p.get("round_stats", {}).get(mode, 0) for p in self.participants),
                default=0
            )
            max_mode_gp[mode] = max(
                (p.get("stats", {}).get(mode, 0) for p in self.participants),
                default=0
            )

        out = []
        for p in self.participants:
            rec = p.get("recency", {})
            r_stats = p.get("round_stats", {})
            gp_stats = p.get("stats", {})
            total_rounds = sum(r_stats.values())
            total_gp = sum(gp_stats.values())

            row = dict(p)
            row["score_step"] = self.get_score_step_for_player(p["id"])
            row["total_rounds"] = total_rounds
            row["total_game_plays"] = total_gp
            row["gp_recency"] = (
                (self.game_play_cnt - rec["last_game_play_cnt"])
                if rec.get("last_game_play_cnt", -1) != -1 else 0
            )
            row["round_recency"] = (
                (self.round_cnt - rec["last_round_cnt"])
                if rec.get("last_round_cnt", -1) != -1 else 0
            )
            row["mode_gp_recency"] = {
                m: ((self.game_play_cnt - rec.get("last_mode_gp_cnt", {}).get(m, -1))
                    if rec.get("last_mode_gp_cnt", {}).get(m, -1) != -1 else 0)
                for m in GAMEPLAY_MODES
            }
            row["mode_round_recency"] = {
                m: ((self.round_cnt - rec.get("last_mode_round_cnt", {}).get(m, -1))
                    if rec.get("last_mode_round_cnt", {}).get(m, -1) != -1 else 0)
                for m in GAMEPLAY_MODES
            }
            row["never_played_any"] = 1 if rec.get("last_game_play_cnt", -1) == -1 else 0
            row["never_played_mode"] = {
                m: (1 if rec.get("last_mode_gp_cnt", {}).get(m, -1) == -1 else 0)
                for m in GAMEPLAY_MODES
            }
            row["total_round_diff"] = max_total_rounds - total_rounds
            row["total_gp_diff"] = max_total_gp - total_gp
            row["mode_round_diff"] = {
                m: max_mode_rounds[m] - r_stats.get(m, 0)
                for m in GAMEPLAY_MODES
            }
            row["mode_gp_diff"] = {
                m: max_mode_gp[m] - gp_stats.get(m, 0)
                for m in GAMEPLAY_MODES
            }
            out.append(row)
        return out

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
            "timer_stopped_at": self.timer_stopped_at,
            "timer_paused_elapsed": self.timer_paused_elapsed,
            "timer_is_stopped": self.timer_is_stopped,
            "scoreboard": _build_scoreboard_groups(self.participants),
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
            "participants": self._enriched_participants(),
            "params": self.params,
            "config": self.config,
            "playbook": self.playbook,
            "active_playbook_id": self.active_playbook_id,
            "visited_playbook_ids": self.visited_playbook_ids,
            "game_play_cnt": self.game_play_cnt,
            "round_cnt": self.round_cnt,
            "gameplay_rounds_played": self.gameplay_rounds_played,
            "gameplay_round_limit": self.gameplay_round_limit,
            "tie_breaker_step_points": self.tie_breaker_step_points,
            "timer_is_stopped": self.timer_is_stopped
        }


quiz_state = QuizState()