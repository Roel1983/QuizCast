# QuizCast — Improvements & New Features Specification

## 1. Stop Timer Button (Halt in Place)

* Add a **Stop Timer** button on the Game Master (GM) screen.

* When clicked, the running visual timer on the TV screen **halts immediately** in place (does **not** hide or disappear).

* It can be restarted/reset as normal on subsequent rounds or stage changes.

## 2. TV Image Sizing & Layout

* The puzzle image must fit the available TV viewport cleanly while preserving its **original aspect ratio** (`1:1` / proportional scaling—never stretched or distorted).

* Use `100%` width and/or height—whichever reaches the available screen boundary first without the other axis overflowing off-screen.

* Reserve dedicated top space for the visual timer bar so the timer never overlaps the image and the image never pushes off-screen.

## 3. Per-Gameplay Round Limit & Confirmation Dialog

* Each gameplay mode supports a configurable **round limit** (`N` rounds) or **unlimited** (`0` / `null` / `∞`).

* The GM screen displays current round progress for the active gameplay block (e.g., `Round 2 / 4` or `Round 2 / ∞`).

* When `rounds_played >= round_limit` (and a finite limit is set), clicking **Next** opens a confirmation dialog:

  * **Yes, only this round**: Draws one additional image (`rounds_played` increments by 1) while keeping the round limit active so it prompts again if clicked once more.

  * **Unlimited**: Removes the round limit (`unlimited`) for the remainder of the current gameplay block and advances immediately.

  * **Cancel**: Closes the dialog without advancing or drawing a new image.

## 4. Playbook (`data/playbook.json`) & Configurable CSS States

* Define show flow cues in `data/playbook.json`. Each item can represent a `scoreboard`, `idle` screen, or one of the four gameplays (`write_down`, `one_to_one`, `single`, `group`), with optional preset parameters (such as `rounds`, `max_players`, `timer_enabled`, `timer_seconds`).

* Render playbook items as clickable buttons on the GM screen.

* Clicking a playbook button applies any preset parameters present on that item and triggers the corresponding stage/gameplay action (including the player confirmation modal for gameplays).

* **Playbook Button States & Configurable CSS Colors:**

  * States: `planned`, `next`, `active`, `done`.

  * Define colors via CSS custom properties (`:root` variables) in `static/gm.css`:

    * `--pb-planned`: `#313244` (upcoming steps not yet reached)

    * `--pb-next`: `#453c2e` / border `#f9e2af` (the step immediately following the currently active step; if no step is active yet, the first step is `next`)

    * `--pb-active`: `#89b4fa` (currently active step)

    * `--pb-done`: `#2b3a36` / border `#a6e3a1` (previously visited/completed steps)

## 5. Global & Per-Mode Counters (Reset on App Start)

* No persistent round-history log file required; counters reset to `0` (or `-1` for "never" recency markers) only when the application starts.

* **Global counters:**

  * `game_play_cnt` (starts at `0`, increments each time a new gameplay is started/confirmed)

  * `round_cnt` (starts at `0`, increments each time a new round/image is shown)

* **Per-participant counters (for each mode `m`):**

  * `game_play_stats[m]` (starts at `0`)

  * `round_stats[m]` (starts at `0`)

  * `last_game_play_cnt` (starts at `-1`) and `last_mode_gp_cnt[m]` (starts at `-1`)

  * `last_round_cnt` (starts at `-1`) and `last_mode_round_cnt[m]` (starts at `-1`)

* **Derived totals:**

  * `total_game_plays = sum(game_play_stats.values())`

  * `total_rounds = sum(round_stats.values())`

## 6. Multi-Stage Weighted Selection & Random Jitter

* **Reference Maxima:** Deficits/maxima comparisons (`max_total_rounds`, `max_mode_rounds`, `max_total_gp`, `max_mode_gp`) are evaluated across **all participants**.

* **Supported Factors & Weights (configurable per gameplay in JSON):**

  * `w_gp_recency`: weight for how many gameplays ago the participant last played (`game_play_cnt - last_game_play_cnt`, or `0` if `-1`)

  * `w_round_recency`: weight for how many rounds ago the participant last played (`round_cnt - last_round_cnt`, or `0` if `-1`)

  * `w_mode_gp_recency`: weight for how many gameplays ago the participant last played this specific mode (`game_play_cnt - last_mode_gp_cnt[m]`, or `0` if `-1`)

  * `w_mode_round_recency`: weight for how many rounds ago the participant last played this specific mode (`round_cnt - last_mode_round_cnt[m]`, or `0` if `-1`)

  * `w_never_played_any`: bonus weight when the participant has never played any game (`last_game_play_cnt == -1`)

  * `w_never_played_mode`: bonus weight when the participant has never played this specific game (`last_mode_gp_cnt[m] == -1`)

  * `w_total_round_diff`: weight for `(max_total_rounds - participant.total_rounds)`

  * `w_mode_round_diff`: weight for `(max_mode_rounds - participant.round_stats[m])`

  * `w_total_gp_diff`: weight for `(max_total_gp - participant.total_game_plays)`

  * `w_mode_gp_diff`: weight for `(max_mode_gp - participant.game_play_stats[m])`

  * **Random Jitter (both supported in a stage):**

    * Additive jitter: `random.uniform(0, w_random_add)`

    * Multiplicative jitter: `random.uniform(max(1.0, w_random_mult_min), max(max(1.0, w_random_mult_min), w_random_mult_max))` (minimum value `>= 1.0`)

* **Ordered Stages per Gameplay:**

  * Each gameplay defines an ordered list of weight dictionaries (`stages`) in JSON.

  * Each participant's score is calculated across every configured stage, producing a tuple `(S1, S2, ..., Sk)`.

  * If a mode has **no stages** (`stages: []`), all participants have equal score (`()`), and selection chooses **randomly**.

  * Across all modes, **equal scores** are broken **randomly**.

## 7. 1 to 1 (Pairs) Selection & UI Score Display

* **Individual Stage Scores:** Each available participant's stage tuple `(S1, S2, ...)` is computed using the same individual scoring logic as any other mode.

* **Eligible Pool from Stage 1:**

  * Look at Stage 1 (`S1`) scores across available participants.

  * Select participants tied for the highest `S1` score.

  * If only **1** participant is in that top `S1` tier, also include the participant(s) in the next-highest `S1` tier so at least two players are available.

* **Candidate Pairs (Top & Bottom by Quiz Score):**

  * From that eligible pool, form candidate pairs by blindly selecting:

    1. The **two participants with the highest quiz scores (`score`)** as a pair.

    2. The **two participants with the lowest quiz scores (`score`)** as a pair.

  * Do not choose from the middle of the pool (which could pit the best player against the worst player when all others have already played), and do not bother deduplicating if the two pairs overlap or if the pool only has two players.

* **Ranking Candidate Pairs:**

  * Evaluate candidate pairs using the **remaining stages** (`S2+`), where each pair's stage score is the **sum** of its two members' stage scores, plus the pair score-difference weight (`w_pair_score_delta * abs(score(p1) - score(p2))`).

  * The highest-scoring pair wins; if scores are equal or no remaining stages apply, choose **randomly**.

* **GM Selection Dialog Display:**

  * Calculate all stages for all participants and display all stage scores clearly in the GM selection dialog so the GM can inspect the full breakdown.