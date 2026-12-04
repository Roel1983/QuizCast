"""
routes.py
HTTP API endpoints and Server-Sent Events stream for GM and TV views.
"""
import json
import os
import time
from flask import Blueprint, render_template, request, jsonify, Response, send_from_directory
from state import quiz_state, GAMEPLAY_MODES
from loader import load_config, load_items, load_participants, load_playbook, _normalize_round_limit
from pool import draw_next_image, set_item_used, reset_all_items
from selector import evaluate_gameplay_proposal

bp = Blueprint("quizcast", __name__)


def _mark_playbook_step(step_id):
    if not step_id:
        return
    if quiz_state.active_playbook_id and quiz_state.active_playbook_id != step_id:
        if quiz_state.active_playbook_id not in quiz_state.visited_playbook_ids:
            quiz_state.visited_playbook_ids.append(quiz_state.active_playbook_id)
    quiz_state.active_playbook_id = step_id


@bp.route("/")
def gm_page():
    return render_template("gm.html")


@bp.route("/tv")
def tv_page():
    return render_template("tv.html")


@bp.route("/media/<path:rel_path>")
def serve_media(rel_path):
    """Serves images/assets from relative paths inside the project folder."""
    safe_root = os.path.abspath(quiz_state.base_dir)
    target = os.path.abspath(os.path.join(safe_root, rel_path))
    if not target.startswith(safe_root + os.sep):
        return "Forbidden", 403
    directory = os.path.dirname(target)
    filename = os.path.basename(target)
    return send_from_directory(directory, filename)


@bp.route("/api/state")
def get_gm_state():
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/load", methods=["POST"])
def api_load_file():
    data = request.json or {}
    kind = data.get("kind")
    rel_path = (data.get("path") or "").strip()
    full_path = os.path.join(quiz_state.base_dir, rel_path)

    if not rel_path or not os.path.exists(full_path):
        return jsonify({"error": f"File not found: {rel_path}"}), 400

    try:
        if kind == "items":
            load_items(full_path)
        elif kind == "participants":
            load_participants(full_path)
        elif kind == "config":
            load_config(full_path)
        elif kind == "playbook":
            load_playbook(full_path)
        else:
            return jsonify({"error": "Invalid file type"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/params", methods=["POST"])
def api_update_params():
    data = request.json or {}
    if "show_timer" in data:
        quiz_state.params["show_timer"] = bool(data["show_timer"])
    if "timer_seconds" in data:
        quiz_state.params["timer_seconds"] = max(1, int(data["timer_seconds"]))
    if "max_players" in data:
        quiz_state.params["max_players"] = max(1, int(data["max_players"]))
    quiz_state.touch()
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/timer/stop", methods=["POST"])
def api_stop_timer():
    if quiz_state.timer_started_at is not None and not quiz_state.timer_is_stopped:
        now = time.time()
        quiz_state.timer_paused_elapsed += max(0.0, now - quiz_state.timer_started_at)
        quiz_state.timer_stopped_at = now
        quiz_state.timer_is_stopped = True
        quiz_state.touch()
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/propose-gameplay", methods=["POST"])
def api_propose_gameplay():
    data = request.json or {}
    gameplay = data.get("gameplay")
    max_players_override = data.get("max_players")
    result = evaluate_gameplay_proposal(gameplay, max_players_override=max_players_override)
    return jsonify({
        "gameplay": gameplay,
        "proposed_ids": result["proposed_ids"],
        "stage_scores": result["stage_scores"]
    })


@bp.route("/api/start-gameplay", methods=["POST"])
def api_start_gameplay():
    data = request.json or {}
    gameplay = data.get("gameplay")
    if gameplay not in GAMEPLAY_MODES:
        return jsonify({"error": "Invalid gameplay mode"}), 400

    player_ids = data.get("player_ids", [])
    cfg = quiz_state.get_gameplay_config(gameplay)

    if "round_limit" in data:
        round_limit = _normalize_round_limit(data.get("round_limit"))
    else:
        round_limit = _normalize_round_limit(cfg.get("round_limit"))

    if "timer_enabled" in data and data["timer_enabled"] is not None:
        quiz_state.params["show_timer"] = bool(data["timer_enabled"])
    elif "timer_enabled" in cfg:
        quiz_state.params["show_timer"] = bool(cfg["timer_enabled"])

    if "timer_seconds" in data and data["timer_seconds"] is not None:
        quiz_state.params["timer_seconds"] = max(1, int(data["timer_seconds"]))
    elif "timer_seconds" in cfg:
        quiz_state.params["timer_seconds"] = max(1, int(cfg["timer_seconds"]))

    if "max_players" in data and data["max_players"] is not None:
        quiz_state.params["max_players"] = max(1, int(data["max_players"]))
    elif "max_players" in cfg:
        quiz_state.params["max_players"] = max(1, int(cfg["max_players"]))

    quiz_state.game_play_cnt += 1
    quiz_state.gameplay_rounds_played = 0
    quiz_state.gameplay_round_limit = round_limit

    quiz_state.active_gameplay = gameplay
    quiz_state.selected_player_ids = player_ids
    quiz_state.current_item = None
    quiz_state.timer_started_at = None
    quiz_state.timer_stopped_at = None
    quiz_state.timer_paused_elapsed = 0.0
    quiz_state.timer_is_stopped = False
    quiz_state.view = "intro"

    id_set = set(player_ids)
    for p in quiz_state.participants:
        if p["id"] in id_set:
            p["stats"][gameplay] = p["stats"].get(gameplay, 0) + 1
            p["recency"]["last_game_play_cnt"] = quiz_state.game_play_cnt
            p["recency"]["last_mode_gp_cnt"][gameplay] = quiz_state.game_play_cnt

    step_id = data.get("playbook_step_id")
    if step_id:
        _mark_playbook_step(step_id)

    quiz_state.touch()
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/next-image", methods=["POST"])
def api_next_image():
    if not quiz_state.active_gameplay:
        return jsonify({"error": "No active gameplay"}), 400
    data = request.json or {}
    ignore_limit_once = bool(data.get("ignore_limit_once", False))
    set_unlimited = bool(data.get("set_unlimited", False))

    res = draw_next_image(ignore_limit_once=ignore_limit_once, set_unlimited=set_unlimited)
    if "error" in res:
        return jsonify({"error": res["error"]}), 400
    if res.get("limit_reached"):
        payload = quiz_state.to_gm_payload()
        payload["limit_reached"] = True
        payload["rounds_played"] = res["rounds_played"]
        payload["round_limit"] = res["round_limit"]
        return jsonify(payload)

    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/view", methods=["POST"])
def api_set_view():
    data = request.json or {}
    view = data.get("view")
    if view in ("idle", "scoreboard"):
        quiz_state.view = view
        quiz_state.active_gameplay = None
        quiz_state.selected_player_ids = []
        quiz_state.current_item = None
        quiz_state.gameplay_rounds_played = 0
        quiz_state.gameplay_round_limit = None
        quiz_state.timer_started_at = None
        quiz_state.timer_stopped_at = None
        quiz_state.timer_paused_elapsed = 0.0
        quiz_state.timer_is_stopped = False

        step_id = data.get("playbook_step_id")
        if step_id:
            _mark_playbook_step(step_id)

        quiz_state.touch()
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/participant/<pid>", methods=["POST"])
def api_update_participant(pid):
    data = request.json or {}
    for p in quiz_state.participants:
        if p["id"] == pid:
            if "available" in data:
                p["available"] = bool(data["available"])
            if "score_delta" in data:
                p["score"] += int(data["score_delta"])
            if "stat_key" in data and "stat_delta" in data:
                key = data["stat_key"]
                if key in p["stats"]:
                    p["stats"][key] = max(0, p["stats"][key] + int(data["stat_delta"]))
            quiz_state.touch()
            break
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/items/toggle", methods=["POST"])
def api_toggle_item():
    data = request.json or {}
    set_item_used(data.get("id"), data.get("used"))
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/api/items/reset", methods=["POST"])
def api_reset_items():
    reset_all_items()
    return jsonify(quiz_state.to_gm_payload())


@bp.route("/stream")
def sse_stream():
    def event_generator():
        last_sent = 0
        while True:
            if quiz_state.last_updated != last_sent:
                last_sent = quiz_state.last_updated
                payload = json.dumps(quiz_state.to_tv_payload())
                yield f"data: {payload}\n\n"
            time.sleep(0.15)
    return Response(event_generator(), mimetype="text/event-stream")
