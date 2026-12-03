import os
import json
import time
from flask import Flask, render_template, send_from_directory, request, Response

app = Flask(__name__)

IMAGE_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Images')
ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}

# Current state pushed to the TV
current_state = {
    "image": None,
    "timestamp": time.time()
}

def get_images():
    if not os.path.exists(IMAGE_FOLDER):
        return []
    files = [
        f for f in os.listdir(IMAGE_FOLDER)
        if os.path.splitext(f)[1].lower() in ALLOWED_EXTENSIONS
    ]
    return sorted(files)

@app.route('/')
def gm_view():
    """Game Master control screen"""
    images = get_images()
    # Format filenames nicely for the GM (e.g., "Kogel_door_de_kerk.jpeg" -> "Kogel door de kerk")
    formatted_images = [
        {"filename": f, "label": os.path.splitext(f)[0].replace('_', ' ')}
        for f in images
    ]
    return render_template('gm.html', images=formatted_images)

@app.route('/tv')
def tv_view():
    """Audience fullscreen display"""
    return render_template('tv.html')

@app.route('/images/<path:filename>')
def serve_image(filename):
    return send_from_directory(IMAGE_FOLDER, filename)

@app.route('/select', methods=['POST'])
def select_image():
    """Endpoint triggered when GM clicks an image or clears the screen"""
    data = request.json
    current_state["image"] = data.get("image")  # None clears the screen
    current_state["timestamp"] = time.time()
    return {"status": "ok"}

@app.route('/stream')
def stream():
    """Server-Sent Events stream so the TV updates instantaneously"""
    def event_stream():
        last_sent = 0
        while True:
            if current_state["timestamp"] != last_sent:
                last_sent = current_state["timestamp"]
                yield f"data: {json.dumps(current_state)}\n\n"
            time.sleep(0.1)
    return Response(event_stream(), mimetype="text/event-stream")

if __name__ == '__main__':
    # Runs locally on port 5000
    app.run(host='127.0.0.1', port=5000, debug=True, threaded=True)
