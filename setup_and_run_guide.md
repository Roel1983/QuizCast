# QuizCast — Setup & Run Guide

Follow these steps to set up and run **QuizCast** locally after cloning or downloading the source files.

---

## 1. Prerequisites

- **Python 3.9+** installed on your computer.
- **Flask** (`pip install flask`).
- A modern web browser (Chrome, Edge, Firefox, or Safari) with two displays (e.g., laptop screen for the Game Master + TV/projector for the Audience screen).

---

## 2. Folder Structure Check

Make sure your downloaded or cloned project folder is organized like this:

```text
QuizCast/
├── app.py
├── routes.py
├── state.py
├── loader.py
├── pool.py
├── selector.py
├── Images/                 # Your quiz puzzle images
├── assets/                 # Optional intro & background images
├── data/
│   ├── config.json         # Screen backgrounds, intro images & gameplay weights
│   ├── playbook.json       # Show flow steps & round presets
│   ├── participants.json   # List of player names
│   └── quiz_items.json     # Image file paths & answers
├── static/
│   ├── gm.css
│   ├── gm.js
│   ├── tv.css
│   └── tv.js
└── templates/
    ├── gm.html
    └── tv.html
```

---

## 3. Install Dependencies

1. Open a terminal (Command Prompt, PowerShell, or Terminal) and navigate into the `QuizCast` folder:
   ```bash
   cd path/to/QuizCast
   ```

2. *(Optional, recommended)* Create and activate a virtual environment:
   - **Windows:**
     ```bash
     python -m venv venv
     venv\Scripts\activate
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. Install Flask:
   ```bash
   pip install flask
   ```

---

## 4. Prepare Your Data Files

Before starting the show, verify the JSON files in the `data/` directory:

- **`data/participants.json`**: Add the names of everyone playing.
- **`data/quiz_items.json`**: Verify that every `"image"` path matches a real file inside `Images/` (relative to the `QuizCast` root folder).
- **`data/config.json`**: Configure optional background/intro images and per-gameplay round limits, timer defaults, and multi-stage selection weights.
- **`data/playbook.json`**: Define the sequence of steps (`idle`, `scoreboard`, `write_down`, `one_to_one`, `single`, `group`) for your show.

*(You can also reload any of these JSON files live from the Game Master screen without restarting the server.)*

---

## 5. Start the Application

Run the Flask server from the `QuizCast` directory:

```bash
python app.py
```

By default, the server starts at `http://127.0.0.1:5000`. Keep this terminal window open while hosting the quiz.

---

## 6. Open the Two Screens

1. **Game Master (GM) Screen (Laptop):**
   - Open your browser and go to:
     ```text
     http://127.0.0.1:5000/
     ```
2. **Audience Screen (TV / Projector):**
   - Open a second browser window, drag it onto the TV/second display, and go to:
     ```text
     http://127.0.0.1:5000/tv
     ```
   - Press **`F11`** (or **`Cmd + Ctrl + F`** on macOS) to put the Audience Screen into fullscreen mode.

---

## 7. Quick Hosting Workflow

1. **Start a Step:** Click the next highlighted step in the **Playbook** bar (or click one of the four gameplay buttons directly).
2. **Confirm Players:** Review the proposed players and stage scores in the confirmation dialog, adjust checkboxes if needed, and click **Start & Show Intro** to display the intro banner on the TV.
3. **Show Images:** Click **Next Image ▶** to display a random unused puzzle image on the TV and reveal the answer on your GM screen.
4. **Score & Advance:** Award points in the **Participants** table, switch to **Show Scoreboard** between segments, and continue through the playbook.
5. **Reset Between Sessions:** Restart `python app.py` (or click **Reset Pool** and reload `participants.json`) to reset scores, play counters, and used images for a fresh game.