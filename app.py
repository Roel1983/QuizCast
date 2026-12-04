"""
app.py
Entry point for the QuizCast Flask web application.
"""
import os
from flask import Flask
from routes import bp
from loader import load_initial_data

def create_app():
    app = Flask(__name__)
    app.register_blueprint(bp)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    load_initial_data(base_dir)
    return app

if __name__ == '__main__':
    application = create_app()
    application.run(host='127.0.0.1', port=5000, debug=True, threaded=True)