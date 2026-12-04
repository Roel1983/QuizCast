"""
routes.py
HTTP API endpoints and Server-Sent Events stream for GM and TV views.
"""
import json
import os
import time
from flask import Blueprint, render_template, request, jsonify, Response, send_from_directory
from state import quiz_state
from loader import load_config, load_items, load_participants
from pool import draw_next_image, set_item_used, reset_all_items
from selector import select_players_for_gameplay

bp = Blueprint("quizcast", __name__)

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

@bp.route("/api/propose-gameplay", methods=["POST"])
def api_propose_gameplay():
    data = request.json or {}
    gameplay = data.get("gameplay")
    proposed_ids = select_players_for_gameplay(gameplay)
    return jsonify({"gameplay": gameplay, "proposed_ids": proposed_ids})

@bp.route("/api/start-gameplay", methods=["POST"])
def api_start_gameplay():
    data = request.json or {}
    gameplay = data.get("gameplay")
    player_ids = data.get("player_ids", [])

    quiz_state.active_gameplay = gameplay
    quiz_state.selected_player_ids = player_ids
    quiz_state.current_item = None
    quiz_state.view = "intro"

    id_set = set(player_ids)
    for p in quiz_state.participants:
        if p["id"] in id_set and gameplay in p["stats"]:
            p["stats"][gameplay] += 1

    quiz_state.touch()
    return jsonify(quiz_state.to_gm_payload())

@bp.route("/api/next-image", methods=["POST"])
def api_next_image():
    if not quiz_state.active_gameplay:
        return jsonify({"error": "No active gameplay"}), 400
    item = draw_next_image()
    if item is None:
        return jsonify({"error": "No unused images left in pool!"}), 400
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