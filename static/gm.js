let appState = null;
let pendingGameplay = null;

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

async function openGameplayDialog(gameplay) {
    pendingGameplay = gameplay;
    const res = await fetch("/api/propose-gameplay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ gameplay })
    });
    const data = await res.json();
    renderDialogPlayers(gameplay, data.proposed_ids);
    document.getElementById("playerDialog").showModal();
}

async function rerollPlayers() {
    if (!pendingGameplay) return;
    const res = await fetch("/api/propose-gameplay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ gameplay: pendingGameplay })
    });
    const data = await res.json();
    renderDialogPlayers(pendingGameplay, data.proposed_ids);
}

function renderDialogPlayers(gameplay, selectedIds) {
    const titles = {
        write_down: "Write Down Round — Players",
        one_to_one: "1 to 1 — Players",
        single: "Single Person — Player",
        group: "Group Round — Players"
    };
    document.getElementById("dialogTitle").textContent = titles[gameplay] || "Select Players";

    const selectedSet = new Set(selectedIds);
    const listEl = document.getElementById("dialogPlayerList");
    listEl.innerHTML = "";

    appState.participants.forEach(p => {
        const count = p.stats[gameplay] ?? 0;
        const row = document.createElement("label");
        row.className = "dialog-item";
        row.innerHTML = `
            <span>
                <input type="checkbox" value="${p.id}" ${selectedSet.has(p.id) ? "checked" : ""}>
                <strong>${p.name}</strong> ${p.available ? "" : "<em>(Away)</em>"}
            </span>
            <span class="muted">Score: ${p.score} | Played: ${count}x</span>
        `;
        listEl.appendChild(row);
    });
}

function closeDialog() {
    document.getElementById("playerDialog").close();
}

function confirmGameplay() {
    const checked = Array.from(document.querySelectorAll("#dialogPlayerList input:checked")).map(el => el.value);
    closeDialog();
    api("/api/start-gameplay", { gameplay: pendingGameplay, player_ids: checked });
}

function nextImage() {
    api("/api/next-image", {});
}

function setView(view) {
    api("/api/view", { view });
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

function renderAll() {
    if (!appState) return;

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

        tr.innerHTML = `
            <td><input type="checkbox" ${p.available ? "checked" : ""} onchange="updateParticipant('${p.id}', { available: this.checked })"></td>
            <td>${p.name}</td>
            <td>${stepperHtml(p.id, p.score, "score_delta", null)}</td>
            <td>${stepperHtml(p.id, p.stats.write_down, "stat_delta", "write_down")}</td>
            <td>${stepperHtml(p.id, p.stats.one_to_one, "stat_delta", "one_to_one")}</td>
            <td>${stepperHtml(p.id, p.stats.single, "stat_delta", "single")}</td>
            <td>${stepperHtml(p.id, p.stats.group, "stat_delta", "group")}</td>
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

function stepperHtml(pid, val, field, statKey) {
    const minusPayload = statKey ? `{ stat_key: '${statKey}', stat_delta: -1 }` : `{ ${field}: -1 }`;
    const plusPayload = statKey ? `{ stat_key: '${statKey}', stat_delta: 1 }` : `{ ${field}: 1 }`;
    return `
        <span class="stepper">
            <button onclick="updateParticipant('${pid}', ${minusPayload})">-</button>
            <span>${val}</span>
            <button onclick="updateParticipant('${pid}', ${plusPayload})">+</button>
        </span>
    `;
}

api("/api/state");