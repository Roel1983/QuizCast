let appState = null;
let pendingGameplay = null;
let pendingPreset = null;
let pendingStageScores = {};

async function api(url, body = null) {
    const opts = body
        ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
        : { method: "GET" };
    const res = await fetch(url, opts);
    const data = await res.json();
    if (!res.ok) {
        showToast(data.error || "Request failed");
        throw new Error(data.error);
    }
    if (data.limit_reached) {
        appState = data;
        renderAll();
        openRoundLimitDialog(data.rounds_played, data.round_limit);
        return data;
    }
    appState = data;
    renderAll();
    return data;
}

function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    setTimeout(() => el.classList.add("hidden"), 3200);
}

function loadJson(kind, inputId) {
    const path = document.getElementById(inputId).value;
    api("/api/load", { kind, path });
}

function saveParams() {
    api("/api/params", {
        show_timer: document.getElementById("paramShowTimer").checked,
        timer_seconds: parseInt(document.getElementById("paramTimerSec").value, 10) || 30,
        max_players: parseInt(document.getElementById("paramMaxPlayers").value, 10) || 4
    });
}

function handlePlaybookClick(step) {
    if (!step) return;
    if (step.action === "idle" || step.action === "scoreboard") {
        setView(step.action, step.id);
        return;
    }
    openGameplayDialog(step.action, {
        playbook_step_id: step.id,
        rounds: step.has_rounds_preset ? step.rounds : undefined,
        max_players: step.max_players,
        timer_enabled: step.timer_enabled,
        timer_seconds: step.timer_seconds
    });
}

async function openGameplayDialog(gameplay, preset = null) {
    pendingGameplay = gameplay;
    pendingPreset = preset;

    const payload = { gameplay };
    if (preset && preset.max_players) {
        payload.max_players = preset.max_players;
    }

    const res = await fetch("/api/propose-gameplay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    pendingStageScores = data.stage_scores || {};
    renderDialogPlayers(gameplay, data.proposed_ids || []);
    document.getElementById("playerDialog").showModal();
}

async function rerollPlayers() {
    if (!pendingGameplay) return;
    const payload = { gameplay: pendingGameplay };
    if (pendingPreset && pendingPreset.max_players) {
        payload.max_players = pendingPreset.max_players;
    }
    const res = await fetch("/api/propose-gameplay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    pendingStageScores = data.stage_scores || {};
    renderDialogPlayers(pendingGameplay, data.proposed_ids || []);
}

function formatStageBreakdown(stagesArr) {
    if (!Array.isArray(stagesArr) || stagesArr.length === 0) {
        return "[Equal / Random]";
    }
    return "[" + stagesArr.map(v => Number(v).toFixed(1)).join(" | ") + "]";
}

function renderDialogPlayers(gameplay, selectedIds) {
    const titles = {
        write_down: "Write Down Round — Players",
        one_to_one: "1 to 1 — Players",
        single: "Single Person — Player",
        group: "Group Round — Players",
        tie_breaker: "Tie Breaker — Tied Candidates"
    };
    document.getElementById("dialogTitle").textContent = titles[gameplay] || "Select Players";

    const subtitleEl = document.getElementById("dialogSubtitle");
    if (gameplay === "tie_breaker") {
        subtitleEl.textContent = selectedIds.length
            ? "Auto-selected highest score tier with 2+ tied players. Points step: 9, 8, 7... per Next Image."
            : "No tied score group (2+ players) found among available participants.";
    } else {
        subtitleEl.textContent = "Stage scores shown per participant. Toggle checkboxes to adjust:";
    }

    const selectedSet = new Set(selectedIds);
    const listEl = document.getElementById("dialogPlayerList");
    listEl.innerHTML = "";

    appState.participants.forEach(p => {
        const count = p.stats[gameplay] ?? 0;
        const stageText = gameplay === "tie_breaker"
            ? `[Score: ${p.score}]`
            : formatStageBreakdown(pendingStageScores[p.id]);
        const row = document.createElement("label");
        row.className = "dialog-item";
        row.innerHTML = `
            <span>
                <input type="checkbox" value="${p.id}" ${selectedSet.has(p.id) ? "checked" : ""}>
                <strong>${p.name}</strong> ${p.available ? "" : "<em>(Away)</em>"}
            </span>
            <span class="stage-pill">${stageText}</span>
            <span class="muted">Score: ${p.score} | GP: ${count}x</span>
        `;
        listEl.appendChild(row);
    });
}

function closeDialog() {
    document.getElementById("playerDialog").close();
}

function confirmGameplay() {
    const checked = Array.from(document.querySelectorAll("#dialogPlayerList input:checked")).map(el => el.value);
    const payload = {
        gameplay: pendingGameplay,
        player_ids: checked
    };
    if (pendingPreset) {
        if (pendingPreset.playbook_step_id) payload.playbook_step_id = pendingPreset.playbook_step_id;
        if (pendingPreset.rounds !== undefined) payload.round_limit = pendingPreset.rounds;
        if (pendingPreset.max_players !== null && pendingPreset.max_players !== undefined) payload.max_players = pendingPreset.max_players;
        if (pendingPreset.timer_enabled !== null && pendingPreset.timer_enabled !== undefined) payload.timer_enabled = pendingPreset.timer_enabled;
        if (pendingPreset.timer_seconds !== null && pendingPreset.timer_seconds !== undefined) payload.timer_seconds = pendingPreset.timer_seconds;
    }
    closeDialog();
    api("/api/start-gameplay", payload);
}

function openRoundLimitDialog(roundsPlayed, roundLimit) {
    const txt = document.getElementById("roundLimitText");
    txt.textContent = `You have played ${roundsPlayed} of ${roundLimit} configured rounds for this gameplay. Draw another image?`;
    document.getElementById("roundLimitDialog").showModal();
}

function closeRoundLimitDialog() {
    document.getElementById("roundLimitDialog").close();
}

function confirmRoundLimitChoice(ignoreLimitOnce, setUnlimited) {
    closeRoundLimitDialog();
    api("/api/next-image", {
        ignore_limit_once: Boolean(ignoreLimitOnce),
        set_unlimited: Boolean(setUnlimited)
    });
}

function nextImage() {
    api("/api/next-image", {});
}

function setView(view, playbookStepId = null) {
    const payload = { view };
    if (playbookStepId) payload.playbook_step_id = playbookStepId;
    api("/api/view", payload);
}

function resetPool() {
    api("/api/items/reset", {});
}

function updateParticipant(pid, payload) {
    api(`/api/participant/${pid}`, payload);
}

function toggleItemUsed(id, used) {
    api("/api/items/toggle", { id, used });
}

function renderPlaybook() {
    const bar = document.getElementById("playbookBar");
    bar.innerHTML = "";
    const steps = appState.playbook || [];
    const activeId = appState.active_playbook_id;
    const visitedSet = new Set(appState.visited_playbook_ids || []);

    let nextStepId = null;
    if (steps.length > 0) {
        if (!activeId) {
            nextStepId = steps[0].id;
        } else {
            const idx = steps.findIndex(s => s.id === activeId);
            if (idx >= 0 && idx + 1 < steps.length) {
                nextStepId = steps[idx + 1].id;
            }
        }
    }

    steps.forEach(step => {
        let stateClass = "pb-planned";
        if (step.id === activeId) {
            stateClass = "pb-active";
        } else if (step.id === nextStepId) {
            stateClass = "pb-next";
        } else if (visitedSet.has(step.id)) {
            stateClass = "pb-done";
        }

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `pb-btn ${stateClass}`;
        btn.textContent = step.label;
        btn.addEventListener("click", () => handlePlaybookClick(step));
        bar.appendChild(btn);
    });
}

function renderAll() {
    if (!appState) return;

    renderPlaybook();

    // Pool counter & params
    document.getElementById("poolCounter").textContent = `${appState.unused_count} / ${appState.total_items}`;
    document.getElementById("paramShowTimer").checked = appState.params.show_timer;
    document.getElementById("paramTimerSec").value = appState.params.timer_seconds;
    document.getElementById("paramMaxPlayers").value = appState.params.max_players;

    // Active gameplay button highlight & Next button state
    document.querySelectorAll(".btn-game").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.gp === appState.active_gameplay);
    });
    document.getElementById("btnNextImage").disabled = !appState.active_gameplay;

    const limitLabel = (appState.gameplay_round_limit === null || appState.gameplay_round_limit === undefined)
        ? "∞"
        : String(appState.gameplay_round_limit);
    const tbSuffix = appState.active_gameplay === "tie_breaker"
        ? ` (±${appState.tie_breaker_step_points ?? 9} pts)`
        : "";
    document.getElementById("roundProgressBadge").textContent =
        `Round ${appState.gameplay_rounds_played ?? 0} / ${limitLabel}${tbSuffix}`;

    // Active stage summary
    const statusEl = document.getElementById("stageStatus");
    const answerEl = document.getElementById("currentAnswer");
    const playersEl = document.getElementById("activePlayersText");
    const previewImg = document.getElementById("gmPreviewImg");

    statusEl.textContent = `TV: ${appState.view.toUpperCase()}${appState.gameplay_label ? " — " + appState.gameplay_label : ""}`;

    const activeNames = appState.participants
        .filter(p => appState.selected_player_ids.includes(p.id))
        .map(p => p.name);
    playersEl.textContent = activeNames.length ? `Players: ${activeNames.join(", ")}` : "";

    if (appState.current_item) {
        answerEl.textContent = appState.current_item.answer;
        previewImg.src = "/media/" + encodeURI(appState.current_item.image);
        previewImg.classList.remove("hidden");
    } else {
        answerEl.textContent = appState.view === "intro" ? "Showing Gameplay Intro on TV" : "No active image";
        previewImg.classList.add("hidden");
    }

    // Participants table
    const tbody = document.getElementById("participantsBody");
    tbody.innerHTML = "";
    const activeSet = new Set(appState.selected_player_ids);

    appState.participants.forEach(p => {
        const tr = document.createElement("tr");
        if (!p.available) tr.classList.add("away");
        if (activeSet.has(p.id)) tr.classList.add("playing");

        const step = p.score_step ?? 10;
        tr.innerHTML = `
            <td><input type="checkbox" ${p.available ? "checked" : ""} onchange="updateParticipant('${p.id}', { available: this.checked })"></td>
            <td>${p.name}</td>
            <td>${stepperHtml(p.id, p.score, "score_delta", null, step)}</td>
            <td>${stepperHtml(p.id, p.stats.write_down, "stat_delta", "write_down", 1)}</td>
            <td>${stepperHtml(p.id, p.stats.one_to_one, "stat_delta", "one_to_one", 1)}</td>
            <td>${stepperHtml(p.id, p.stats.single, "stat_delta", "single", 1)}</td>
            <td>${stepperHtml(p.id, p.stats.group, "stat_delta", "group", 1)}</td>
            <td>${stepperHtml(p.id, p.stats.tie_breaker ?? 0, "stat_delta", "tie_breaker", 1)}</td>
        `;
        tbody.appendChild(tr);
    });

    // Scrollable image checklist
    const listEl = document.getElementById("itemsChecklist");
    listEl.innerHTML = "";
    appState.items.forEach(item => {
        const row = document.createElement("label");
        row.className = "check-row" + (item.used ? " used" : "");
        row.innerHTML = `
            <input type="checkbox" ${item.used ? "checked" : ""} onchange="toggleItemUsed('${item.id}', this.checked)">
            <span>${item.answer}</span>
        `;
        listEl.appendChild(row);
    });
}

function stepperHtml(pid, val, field, statKey, unitAmount = 1) {
    const minusPayload = statKey
        ? `{ stat_key: '${statKey}', stat_delta: -${unitAmount} }`
        : `{ ${field}: -${unitAmount} }`;
    const plusPayload = statKey
        ? `{ stat_key: '${statKey}', stat_delta: ${unitAmount} }`
        : `{ ${field}: ${unitAmount} }`;
    const titleAttr = field === "score_delta" ? ` title="Step: ±${unitAmount}"` : "";
    return `
        <span class="stepper"${titleAttr}>
            <button onclick="updateParticipant('${pid}', ${minusPayload})">-</button>
            <span>${val}</span>
            <button onclick="updateParticipant('${pid}', ${plusPayload})">+</button>
        </span>
    `;
}

api("/api/state");