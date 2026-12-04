let timerInterval = null;

function applyBackground(el, relPath) {
    if (relPath) {
        el.style.backgroundImage = `url('/media/${encodeURI(relPath)}')`;
    } else {
        el.style.backgroundImage = "none";
    }
}

function stopTimer() {
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
}

function startVisualTimer(showTimer, durationSec, startedAtEpoch) {
    stopTimer();
    const container = document.getElementById("timerContainer");
    const bar = document.getElementById("timerBar");
    const text = document.getElementById("timerText");

    if (!showTimer || !startedAtEpoch) {
        container.classList.add("hidden");
        return;
    }

    container.classList.remove("hidden");

    function tick() {
        const elapsed = Date.now() / 1000 - startedAtEpoch;
        const remaining = Math.max(0, durationSec - elapsed);
        const pct = Math.max(0, Math.min(100, (remaining / durationSec) * 100));
        bar.style.width = `${pct}%`;
        text.textContent = `${Math.ceil(remaining)}s`;
        if (remaining <= 0) {
            stopTimer();
        }
    }

    tick();
    timerInterval = setInterval(tick, 100);
}

function renderTv(data) {
    const views = ["idle", "intro", "puzzle", "scoreboard"];
    views.forEach(v => {
        document.getElementById(`view-${v}`).classList.toggle("hidden", data.view !== v);
    });

    if (data.view === "idle") {
        stopTimer();
        applyBackground(document.getElementById("view-idle"), data.idle_background);
    }

    if (data.view === "intro") {
        stopTimer();
        document.getElementById("introTitle").textContent = data.gameplay_label;
        const introImg = document.getElementById("introImg");
        if (data.intro_image) {
            introImg.src = "/media/" + encodeURI(data.intro_image);
            introImg.classList.remove("hidden");
        } else {
            introImg.classList.add("hidden");
        }

        const pillsEl = document.getElementById("introPlayers");
        pillsEl.innerHTML = "";
        data.selected_players.forEach(name => {
            const pill = document.createElement("div");
            pill.className = "player-pill";
            pill.textContent = name;
            pillsEl.appendChild(pill);
        });
    }

    if (data.view === "puzzle") {
        const puzzleImg = document.getElementById("puzzleImg");
        if (data.current_image) {
            puzzleImg.src = "/media/" + encodeURI(data.current_image);
        }
        startVisualTimer(data.show_timer, data.timer_seconds, data.timer_started_at);
    }

    if (data.view === "scoreboard") {
        stopTimer();
        applyBackground(document.getElementById("view-scoreboard"), data.scoreboard_background);
        const listEl = document.getElementById("scoreboardList");
        listEl.innerHTML = "";
        data.scoreboard.forEach((entry, index) => {
            const row = document.createElement("div");
            row.className = "score-row";
            row.innerHTML = `
                <span>#${index + 1} &nbsp; ${entry.name}</span>
                <span>${entry.score} pts</span>
            `;
            listEl.appendChild(row);
        });
    }
}

const evtSource = new EventSource("/stream");
evtSource.onmessage = event => {
    const data = JSON.parse(event.data);
    renderTv(data);
};