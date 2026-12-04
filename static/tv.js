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

function renderTimerState(data) {
    stopTimer();
    const container = document.getElementById("timerContainer");
    const spacer = document.getElementById("timerSpacer");
    const bar = document.getElementById("timerBar");
    const text = document.getElementById("timerText");

    const showTimer = Boolean(data.show_timer);
    const durationSec = Math.max(1, Number(data.timer_seconds) || 30);
    const startedAt = data.timer_started_at;
    const isStopped = Boolean(data.timer_is_stopped);
    const stoppedAt = data.timer_stopped_at;
    const pausedElapsed = Number(data.timer_paused_elapsed) || 0;

    if (!showTimer || !startedAt) {
        container.classList.add("hidden");
        spacer.classList.remove("hidden");
        return;
    }

    container.classList.remove("hidden");
    spacer.classList.add("hidden");

    function updateVisual(elapsedSec) {
        const remaining = Math.max(0, durationSec - elapsedSec);
        const pct = Math.max(0, Math.min(100, (remaining / durationSec) * 100));
        bar.style.width = `${pct}%`;
        text.textContent = `${Math.ceil(remaining)}s`;
        return remaining;
    }

    if (isStopped) {
        const totalElapsed = pausedElapsed > 0
            ? pausedElapsed
            : (stoppedAt ? Math.max(0, stoppedAt - startedAt) : 0);
        updateVisual(totalElapsed);
        return;
    }

    function tick() {
        const currentSeg = Math.max(0, (Date.now() / 1000) - startedAt);
        const remaining = updateVisual(pausedElapsed + currentSeg);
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
        renderTimerState(data);
    }

    if (data.view === "scoreboard") {
        stopTimer();
        applyBackground(document.getElementById("view-scoreboard"), data.scoreboard_background);
        const listEl = document.getElementById("scoreboardList");
        listEl.innerHTML = "";
        (data.scoreboard || []).forEach(entry => {
            let namesText = "";
            if (typeof entry.label === "string" && entry.label.trim()) {
                namesText = entry.label.trim();
            } else if (Array.isArray(entry.names) && entry.names.length > 0) {
                namesText = entry.names.filter(Boolean).join(" and ");
            } else if (typeof entry.name === "string" && entry.name.trim()) {
                namesText = entry.name.trim();
            }
            const rankNum = entry.rank ?? 1;
            const scoreVal = entry.score ?? 0;
            const row = document.createElement("div");
            row.className = "score-row";
            if (rankNum === 1) row.classList.add("rank-1");
            row.innerHTML = `
                <span>#${rankNum} ${namesText}</span>
                <span>${scoreVal} pts</span>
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
