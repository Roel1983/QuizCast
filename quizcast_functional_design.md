# QuizCast — Functional Design Document

## 1. Overview & Purpose
**QuizCast** is a local, dual-screen quiz hosting application designed for party games (initially Dutch idioms / *gezegdes en spreekwoorden*, while remaining generic enough for any image-based quiz).

* **Screen 1 — Game Master (GM) Screen:** Laptop/control display used by the host to load data, configure round parameters, manage participants, trigger gameplays, control timers, advance images, and manually update scores/stats.
* **Screen 2 — Audience Screen (TV):** Fullscreen browser display (`F11`) showing gameplay intro screens, active quiz images, optional countdown timers, and the live scoreboard.

---

## 2. Architecture & Design Principles
* **Single Responsibility Principle (SRP):** The codebase is split into small, single-purpose Python, HTML, CSS, and JavaScript files so individual components can be replaced cleanly without rewriting large files.
* **Backend-Driven State:** Python (Flask) maintains the single source of truth in memory and pushes real-time updates to the Audience Screen via Server-Sent Events (SSE).
* **Zero-Database Setup:** All input configuration comes from plain JSON files loaded from disk.

---

## 3. Data Structures (Input JSON Files)

### 3.1 Quiz Items / Images JSON (`quiz_items.json`)
Defines the pool of images and their metadata.
```json
[
  {
    "id": "item_01",
    "image": "Images/Kogel_door_de_kerk.jpeg",
    "answer": "De kogel is door de kerk",
    "hint": "",
    "category": "Algemeen"
  }
]
```
* `image`: Relative path to the image file from the project root.
* `answer`: Shown only on the GM screen so the host knows the exact idiom.
* `hint` / `category`: Optional metadata for future filtering or GM reference.

### 3.2 Participants JSON (`participants.json`)
Defines the players joining the quiz.
```json
[
  { "name": "Jan" },
  { "name": "Piet" },
  { "name": "Klaas" },
  { "name": "Marie" },
  { "name": "Sophie" }
]
```
Upon loading, the application initializes runtime state per participant:
* `id`: Auto-generated unique identifier.
* `name`: Player's display name.
* `available`: Boolean (`true` by default; unchecked when temporarily away).
* `score`: Integer (`0` by default).
* `stats`: Object tracking how many times the player participated in each gameplay:
  ```json
  {
    "write_down": 0,
    "one_to_one": 0,
    "single": 0,
    "group": 0
  }
  ```

---

## 4. Gameplays & Auto-Selection Rules

The application supports **4 distinct gameplays**. Before running any auto-selection algorithm, participants with `available == false` are excluded.

### 4.1 Gameplay Types
1. **Write Down Round (`write_down`)**
   * **Concept:** Selected players write down their guess within the time limit.
   * **Player Count:** Up to $N$ players (configurable on GM screen, default = `4`).
   * **Auto-Selection:**
     1. Finds the minimum `write_down` play count among all available participants.
     2. Collects only the available participants who share that exact minimum play count.
     3. Randomly selects up to $N$ participants from that lowest-count group (or all of them if fewer than $N$ are in that group).

2. **1 to 1 (`one_to_one`)**
   * **Concept:** Two players face off head-to-head.
   * **Player Count:** Always `2` players.
   * **Auto-Selection:**
     1. Finds the minimum `one_to_one` play count among all available participants and collects only the participants sharing that exact minimum count.
     2. Evaluates all possible pairs within that group and selects the pair with the **smallest absolute score difference** ($|score_A - score_B|$).
     3. If multiple pairs share the smallest score difference (including ties at $0$), picks one of those pairs at random.

3. **Single Person (`single`)**
   * **Concept:** One player is in the hot seat.
   * **Player Count:** Always `1` player.
   * **Auto-Selection:** Collects all available participants sharing the exact lowest `single` play count and picks `1` player at random.

4. **Group Round (`group`)**
   * **Concept:** Collaborative or fast-paced small-group round.
   * **Player Count:** Up to $N$ players (configurable on GM screen, default = `4`).
   * **Auto-Selection:** Identical to *Write Down Round* — collects only available participants sharing the exact lowest `group` play count and randomly selects up to $N$ of them.

### 4.2 Stat Tracking & Manual Overrides
* When a gameplay round starts with a set of selected players, each selected player's play count for that specific gameplay automatically increments by `+1`.
* If the GM swaps a player manually before or during the round, or needs to correct counts, the GM screen provides `+` and `-` buttons per gameplay stat per player.

---

## 5. Screen Specifications

### 5.1 Game Master (GM) Screen (`/`)
Organized into four clear functional zones:

1. **Setup & Data Bar**
   * Input / selector to load `quiz_items.json` and `participants.json`.
   * Live counter showing **Remaining Unused Images** (e.g., `16 / 21 remaining`) + option to reset used pool.

2. **Round Parameters Bar**
   * **Show Timer:** Checkbox (`true` / `false`).
   * **Timer Duration:** Number input in seconds (e.g., `30`).
   * **Max Players (Write Down / Group):** Number input (default `4`).

3. **Gameplay & Stage Controls**
   * **Gameplay Buttons:**
     * `Write Down Round`
     * `1 to 1`
     * `Single Person`
     * `Group Round`
     * Clicking a gameplay button runs auto-selection, increments stats for the selected players, and switches the TV screen to the **Gameplay Intro** view showing the gameplay intro image and the selected players' names.
     * Clicking the same gameplay button again (e.g., running consecutive `1 to 1` matchups with new players) re-runs player selection, updates stats, and shows a fresh **Gameplay Intro** screen for the new lineup.
   * **Active Round Controls:**
     * **Next Button:** Enabled *only* while inside an active gameplay. Draws a random unused image from the pool, marks it as used, updates the remaining counter, displays the image + answer on the GM screen, and pushes the image (and optional timer) to the TV screen. Pressing **Next** repeatedly plays multiple images with the same selected participants.
     * **Re-roll Players / Manual Player Toggle:** Allows adjusting selected players on the intro screen before pressing **Next**.
   * **View Buttons:**
     * `Show Scoreboard`: Switches TV screen to the live leaderboard.
     * `Blank Screen`: Clears the TV screen to black between segments.

4. **Participants Table (Live Roster)**
   * Displays all loaded participants with:
     * **Present Checkbox:** Checked = available; unchecked = away (excluded from auto-selection, row visually dimmed).
     * **Name** (highlighted if currently active in the round).
     * **Score:** Current points with `-` and `+` buttons.
     * **Gameplay Counts:** Columns for `WD`, `1v1`, `1P`, `GRP`, each with `-` and `+` buttons.

---

### 5.2 Audience Screen (`/tv`)
A clean, distraction-free display controlled entirely by the GM screen:

1. **Blank / Standby View:** Solid dark background.
2. **Gameplay Intro View:**
   * Displays the gameplay's intro graphic/banner (e.g., `assets/intro_write_down.png` or styled title card if no custom image is provided).
   * Prominently lists the **Selected Participants** for the upcoming round.
3. **Active Puzzle View:**
   * Displays the current idiom image centered and scaled to fit (`contain`).
   * If **Show Timer** is enabled, displays a clean countdown bar/clock starting when the image appears.
4. **Scoreboard View:**
   * Displays all participants sorted from highest to lowest score with clean visual hierarchy.

---

## 6. Proposed SRP File Structure

```text
QuizCast/
├── app.py                  # Flask entry point & server startup
├── routes.py               # HTTP endpoints & SSE stream handler
├── state.py                # Central in-memory state container
├── loader.py               # JSON file loading & validation (items & participants)
├── pool.py                 # Random unused image selection & pool tracking
├── selector.py             # Auto-selection algorithms for all 4 gameplays
├── Images/                 # Quiz puzzle images
├── assets/                 # Gameplay intro images (optional)
├── data/
│   ├── quiz_items.json     # Image paths & idiom answers
│   └── participants.json   # Participant names
├── static/
│   ├── gm.css              # GM screen styling
│   ├── gm.js               # GM screen UI logic & API calls
│   ├── tv.css              # TV screen styling
│   └── tv.js               # TV SSE listener, timer & view switcher
└── templates/
    ├── gm.html             # GM screen HTML structure
    └── tv.html             # TV screen HTML structure
```

---

## 7. Open Questions to Confirm Before Coding
1. **Gameplay Intro Images:** Do you already have specific image files for introducing each of the 4 gameplays, or should QuizCast support both custom intro images (defined in config/JSON) and a clean automatic title card fallback?
2. **Timer Behavior:** When the timer hits `0`, should the image stay visible on the TV with a "Time's Up" indicator until you press **Next**, or hide the image automatically?