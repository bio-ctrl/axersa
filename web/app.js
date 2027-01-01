const $ = (id) => document.getElementById(id);

function readCookie(name) {
  const prefix = name + "=";
  const row = document.cookie.split("; ").find(value => value.startsWith(prefix));
  return row ? decodeURIComponent(row.slice(prefix.length)) : null;
}
async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const method = String(options.method || "GET").toUpperCase();
  if (state.authEnabled && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = readCookie("axersa_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  const response = await fetch(url, {
    ...options,
    headers,
    credentials: "same-origin"
  });
  if (response.status === 401 && state.authEnabled && !url.includes("/api/auth/")) {
    window.location.reload();
  }
  return response;
}
const state = {
  subjects: [], selected: null, socket: null, demoEnabled: false,
  authEnabled: false, recognition: null, voiceActive: false, companionRuntime: null
};

function fmt(value, digits = 0) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toFixed(digits);
}
function timeLabel(value) {
  if (!value) return "—";
  return new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
function prettyState(value) { return (value || "AWAITING").replaceAll("_", " "); }
function setRing(snapshot) {
  const g = snapshot && snapshot.glucose ? snapshot.glucose : {};
  const count = g.samples_2h || 0;
  const coverage = Math.min(100, count / 12 * 100);
  $("ring-progress").style.strokeDashoffset = String(100 - coverage);
  $("ring-progress").style.stroke = snapshot && snapshot.observed_state === "GLUCOSE_RISING" ? "var(--gold)" : "var(--mint)";
  $("core-state").textContent = prettyState(snapshot && snapshot.observed_state);
  $("core-substate").textContent = count ? "Recent samples received" : "No recent glucose samples";
  $("core-glucose").textContent = fmt(g.latest_mg_dl);
  $("core-hrv").textContent = fmt(snapshot && snapshot.wearable && snapshot.wearable.hrv_ms);
  $("signal-count").textContent = count ? count + " samples / 2h" : "No data";
  $("core-updated").textContent = snapshot && snapshot.updated_at ? timeLabel(snapshot.updated_at) : "WAITING FOR INPUT";
}
function setMetrics(s) {
  if (!s) return;
  const g = s.glucose || {}, w = s.wearable || {};
  $("selected-subject").textContent = s.subject_id;
  $("glucose-value").textContent = fmt(g.latest_mg_dl);
  $("glucose-source").textContent = g.source ? "Origin · " + g.source : "Awaiting stream";
  $("glucose-delta").textContent = g.slope_mg_dl_min === null ? "—" : (g.slope_mg_dl_min > 0 ? "+" : "") + fmt(g.slope_mg_dl_min, 2) + "/m";
  $("hrv-value").textContent = fmt(w.hrv_ms);
  $("hrv-source").textContent = w.source ? "Origin · " + w.source : "Awaiting stream";
  $("hrv-delta").textContent = w.hrv_delta_percent_vs_recent_median === null ? "—" : (w.hrv_delta_percent_vs_recent_median > 0 ? "+" : "") + fmt(w.hrv_delta_percent_vs_recent_median, 1) + "%";
  $("heart-value").textContent = fmt(w.heart_rate_bpm);
  $("sleep-value").textContent = fmt(w.sleep_minutes);
  $("sleep-delta").textContent = w.sleep_gap_vs_8h_reference_minutes === null ? "—" : fmt(w.sleep_gap_vs_8h_reference_minutes) + "m gap";
  $("strain-value").textContent = fmt(w.strain_score, 1);
  $("stability-value").textContent = g.variability_cv_percent === null ? "Awaiting samples" : "CV " + fmt(g.variability_cv_percent, 1) + "%";
  setRing(s);
}
function renderFleet(fleet) {
  $("fleet-count").textContent = String(fleet.subject_count || 0).padStart(2, "0") + " SUBJECTS";
  const root = $("fleet-summary");
  if (!fleet.subjects || !fleet.subjects.length) {
    root.innerHTML = '<div class="empty-state">No connected subjects. Ingest data or start the labeled demo.</div>';
    return;
  }
  root.innerHTML = fleet.subjects.map((s) => {
    const selected = s.subject_id === state.selected ? " selected" : "";
    const dot = s.observed_state === "GLUCOSE_RISING" ? "rising" : (s.observed_state === "RECOVERY_SIGNAL_GAP" ? "gap" : "");
    return '<div class="fleet-card' + selected + '" data-subject="' + s.subject_id + '">' +
      '<span class="fleet-id"><i class="state-dot ' + dot + '"></i>' + s.subject_id + '</span>' +
      '<strong class="fleet-state">' + prettyState(s.observed_state) + '</strong>' +
      '<span class="fleet-reading">G ' + fmt(s.last_glucose_mg_dl) + ' · HR ' + fmt(s.last_heart_rate_bpm) + '</span></div>';
  }).join("");
  root.querySelectorAll("[data-subject]").forEach((card) => card.addEventListener("click", () => {
    state.selected = card.dataset.subject;
    $("provider-subject").value = state.selected;
    const selected = state.subjects.find((item) => item.subject_id === state.selected);
    setMetrics(selected);
    renderFleet(fleet);
    refreshTimeline();
    refreshProviders();
    refreshAmbient();
  }));
}
function renderActions(events) {
  const actions = (events || []).filter((e) => e.event_type === "system.trigger").slice(-8).reverse();
  const root = $("action-feed");
  if (!actions.length) {
    root.innerHTML = '<div class="empty-state">No state transitions recorded.</div>';
    return;
  }
  root.innerHTML = actions.map((e) => '<div class="action-item"><div class="action-symbol">↗</div>' +
    '<div class="action-text"><strong>' + prettyState(e.payload.to) + '</strong><small>' +
    (e.payload.message || "Signal transition published to command surface.") + ' · ' + e.subject_id +
    '</small></div><span class="action-time">' + timeLabel(e.recorded_at) + '</span></div>').join("");
}
function pathFor(points, min, max) {
  if (!points.length) return "";
  const span = Math.max(1, max - min);
  return points.map((p, i) => {
    const x = 16 + i * (726 / Math.max(1, points.length - 1));
    const y = 224 - ((p.value - min) / span) * 188;
    return (i ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
  }).join(" ");
}
function renderChart(timeline) {
  const glucose = (timeline.glucose || []).map(p => ({...p, value: Number(p.value)}));
  const hrv = (timeline.hrv || []).map(p => ({...p, value: Number(p.value)}));
  if (!glucose.length && !hrv.length) {
    ["glucose-line","hrv-line","projection-line","glucose-area"].forEach(id => $(id).setAttribute("d",""));
    $("chart-range").textContent = "AWAITING HISTORICAL INPUT";
    return;
  }
  const gValues = glucose.map(p => p.value), hValues = hrv.map(p => p.value);
  const projections = (timeline.projection || []).map(p => Number(p.glucose_mg_dl));
  const gMin = gValues.length ? Math.min(...gValues, ...projections) - 6 : 0;
  const gMax = gValues.length ? Math.max(...gValues, ...projections) + 6 : 1;
  const hMin = hValues.length ? Math.min(...hValues) - 6 : 0;
  const hMax = hValues.length ? Math.max(...hValues) + 6 : 1;
  const gPath = pathFor(glucose, gMin, gMax), hPath = pathFor(hrv, hMin, hMax);
  $("glucose-line").setAttribute("d", gPath);
  $("hrv-line").setAttribute("d", hPath);
  $("glucose-area").setAttribute("d", gPath ? gPath + " L742,224 L16,224 Z" : "");
  if (projections.length && glucose.length) {
    const last = glucose[glucose.length - 1].value;
    const end = projections[projections.length - 1];
    const startY = 224 - ((last - gMin) / Math.max(1, gMax - gMin)) * 188;
    const endY = 224 - ((end - gMin) / Math.max(1, gMax - gMin)) * 188;
    $("projection-line").setAttribute("d", "M742," + startY + " L984," + endY);
  } else $("projection-line").setAttribute("d", "");
  const lastG = gPath ? gPath.split(" ").at(-1).slice(1).split(",") : null;
  const lastH = hPath ? hPath.split(" ").at(-1).slice(1).split(",") : null;
  if (lastG) { $("glucose-dot").setAttribute("cx",lastG[0]); $("glucose-dot").setAttribute("cy",lastG[1]); }
  if (lastH) { $("hrv-dot").setAttribute("cx",lastH[0]); $("hrv-dot").setAttribute("cy",lastH[1]); }
  const first = glucose[0]?.timestamp || hrv[0]?.timestamp;
  const last = glucose.at(-1)?.timestamp || hrv.at(-1)?.timestamp;
  $("chart-range").textContent = (first ? timeLabel(first) : "—") + " → " + (last ? timeLabel(last) : "—") + " · " + glucose.length + " GLUCOSE SAMPLES";
}
async function refreshTimeline() {
  if (!state.selected) return;
  try {
    const result = await apiFetch("/api/timeline?subject_id=" + encodeURIComponent(state.selected));
    renderChart(await result.json());
  } catch (err) { console.error("timeline refresh failed", err); }
}



function selectedProviderSubject() {
  const typed = $("provider-subject").value.trim();
  return typed || state.selected;
}
function renderProviderConnections(payload) {
  const root = $("provider-grid");
  root.replaceChildren();
  const providers = payload.providers || [];
  const connectedCount = providers.filter(item => item.connected).length;
  $("provider-connection-count").textContent = connectedCount + " CONNECTED";
  providers.forEach((provider) => {
    const card = document.createElement("article");
    card.className = "provider-card";
    const head = document.createElement("div");
    head.className = "provider-card-head";
    const name = document.createElement("strong");
    name.textContent = provider.name;
    const status = document.createElement("span");
    status.className = "provider-status " + (provider.connected ? "connected" : (provider.configured ? "ready" : "locked"));
    status.textContent = provider.connected ? "CONNECTED" : (provider.configured ? "READY TO CONNECT" : "NOT CONFIGURED");
    head.append(name, status);
    const description = document.createElement("p");
    description.textContent = provider.access_note || "";
    const actions = document.createElement("div");
    actions.className = "provider-actions";
    if (provider.type === "official_oauth") {
      if (provider.connected) {
        const sync = document.createElement("button");
        sync.className = "button";
        sync.type = "button";
        sync.textContent = "Sync recent data";
        sync.addEventListener("click", () => syncProvider(provider.id));
        const disconnect = document.createElement("button");
        disconnect.className = "button";
        disconnect.type = "button";
        disconnect.textContent = "Disconnect";
        disconnect.addEventListener("click", () => disconnectProvider(provider.id));
        actions.append(sync, disconnect);
      } else {
        const connect = document.createElement("button");
        connect.className = "button";
        connect.type = "button";
        connect.textContent = "Connect account";
        connect.disabled = !provider.configured;
        connect.addEventListener("click", () => connectProvider(provider.id));
        actions.append(connect);
      }
    } else {
      const note = document.createElement("span");
      note.className = "provider-access-note";
      note.textContent = provider.type === "native_ios_bridge"
        ? "Native iOS bridge required"
        : (provider.configured ? "Partner relay configured" : "Vendor access required");
      actions.append(note);
    }
    card.append(head, description, actions);
    root.append(card);
  });
}
async function refreshProviders() {
  if (!$("provider-subject").value.trim() && state.selected) {
    $("provider-subject").value = state.selected;
  }
  const subject = selectedProviderSubject();
  const url = "/api/providers/config" + (subject ? "?subject_id=" + encodeURIComponent(subject) : "");
  try {
    const response = await apiFetch(url);
    if (!response.ok) throw new Error("Provider configuration unavailable");
    renderProviderConnections(await response.json());
  } catch (err) {
    console.error("provider refresh failed", err);
    $("provider-grid").textContent = "Provider settings could not be loaded.";
  }
}
function connectProvider(provider) {
  const subject = selectedProviderSubject();
  if (!subject) {
    alert("Select a subject or enter a subject ID before connecting a provider.");
    return;
  }
  window.location.assign(
    "/api/providers/" + encodeURIComponent(provider) + "/connect?subject_id=" +
    encodeURIComponent(subject)
  );
}
async function syncProvider(provider) {
  const subject = selectedProviderSubject();
  if (!subject) return;
  const end = new Date();
  const start = new Date(end.getTime() - 6 * 24 * 60 * 60 * 1000);
  const datePart = value => value.toISOString().slice(0, 10);
  const query = "?subject_id=" + encodeURIComponent(subject) +
    "&start_date=" + datePart(start) + "&end_date=" + datePart(end);
  try {
    const response = await apiFetch("/api/providers/" + encodeURIComponent(provider) + "/sync" + query, {method:"POST"});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Provider sync failed");
    alert("Provider sync completed. " + JSON.stringify(result));
    await refresh();
  } catch (err) {
    alert(err.message);
  }
}
async function disconnectProvider(provider) {
  const subject = selectedProviderSubject();
  if (!subject || !window.confirm("Remove Axersa's stored " + provider + " connection tokens for this subject?")) return;
  try {
    const response = await apiFetch(
      "/api/providers/" + encodeURIComponent(provider) + "?subject_id=" + encodeURIComponent(subject),
      {method:"DELETE"}
    );
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Disconnect failed");
    await refreshProviders();
  } catch (err) {
    alert(err.message);
  }
}

function renderWhy(explanation) {
  const drivers = explanation.drivers || [];
  $("signal-why").textContent = drivers.length
    ? drivers.join(" ")
    : "No descriptive rule explanation is available.";
  const trajectory = explanation.trajectory || {};
  $("trajectory-why").textContent = trajectory.points
    ? "Trajectory: " + trajectory.method.replaceAll("_", " ") +
      " · " + trajectory.points + " points · slope " +
      fmt(trajectory.slope_mg_dl_min, 2) + " mg/dL/min · residual SD " +
      fmt(trajectory.residual_sd_mg_dl, 1) + " mg/dL. " + trajectory.note
    : trajectory.note || "No extrapolation available.";
}

function renderScore(score) {
  $("daily-score").textContent = fmt(score.overall_score);
  const status = $("score-status");
  status.className = "score-status " + (score.status_color || "neutral");
  status.textContent = (score.status_label || "AWAITING DATA").replaceAll("_", " ") + " · COVERAGE ONLY";
  const labels = {
    glucose_coverage: "Glucose samples",
    biometric_coverage: "Biometric fields",
    context_coverage: "Context categories",
    time_coverage: "Time-window spread"
  };
  const root = $("score-breakdown");
  root.replaceChildren();
  Object.entries(score.components || {}).forEach(([key, value]) => {
    const row = document.createElement("div");
    row.className = "score-component";
    const name = document.createElement("span");
    name.textContent = labels[key] || key.replaceAll("_", " ");
    const amount = document.createElement("strong");
    amount.textContent = String(value) + "/25";
    row.append(name, amount);
    root.append(row);
  });
}
function renderAmbientEvents(events) {
  const root = $("ambient-event-list");
  root.replaceChildren();
  if (!events || !events.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No ambient notes recorded for this subject.";
    root.append(empty);
    return;
  }
  events.forEach((event) => {
    const row = document.createElement("div");
    row.className = "ambient-event";
    const title = document.createElement("strong");
    title.textContent = String(event.category || "context").replaceAll("_", " ").toUpperCase();
    const note = document.createElement("span");
    note.textContent = event.summary || event.raw_text || "";
    const time = document.createElement("small");
    time.textContent = timeLabel(event.timestamp) + (event.needs_review ? " · REVIEW" : "");
    row.append(title, note, time);
    root.append(row);
  });
}
async function refreshAmbient() {
  if (!state.selected) {
    $("daily-score").textContent = "—";
    $("score-status").textContent = "SELECT A SUBJECT";
    $("score-breakdown").replaceChildren();
    renderAmbientEvents([]);
    return;
  }
  try {
    const query = "?subject_id=" + encodeURIComponent(state.selected);
    const results = await Promise.all([
      apiFetch("/api/metabolic/score" + query).then(r => {
        if (!r.ok) throw new Error("Score request failed");
        return r.json();
      }),
      apiFetch("/api/ambient/events" + query + "&limit=6").then(r => {
        if (!r.ok) throw new Error("Ambient event request failed");
        return r.json();
      }),
      apiFetch("/api/metabolic/explanation" + query).then(r => {
        if (!r.ok) throw new Error("Signal explanation request failed");
        return r.json();
      })
    ]);
    renderScore(results[0]);
    renderAmbientEvents(results[1].events || []);
    renderWhy(results[2]);
  } catch (err) {
    console.error("ambient context refresh failed", err);
    $("score-status").textContent = "CONTEXT SERVICE UNAVAILABLE";
  }
}

function stopVoiceCapture() {
  state.voiceActive = false;
  if (state.recognition) {
    try { state.recognition.stop(); } catch (_) {}
  }
  $("voice-start").disabled = false;
  $("voice-stop").disabled = true;
}
function setupVoiceCapture() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    $("voice-start").disabled = true;
    $("voice-status").textContent = "This browser does not expose speech recognition. Type or paste a transcript instead.";
    return;
  }
  $("voice-start").addEventListener("click", () => {
    if (!$("voice-consent").checked) {
      alert("Confirm microphone permission for this one transcription session first.");
      return;
    }
    if (!window.isSecureContext) {
      $("voice-status").textContent = "Voice capture requires HTTPS or localhost.";
      return;
    }
    try {
      const recognition = new SpeechRecognition();
      state.recognition = recognition;
      state.voiceActive = true;
      const existing = $("ambient-note").value.trim();
      let finalized = "";
      recognition.lang = navigator.language || "en-US";
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;
      $("voice-start").disabled = true;
      $("voice-stop").disabled = false;
      $("voice-status").textContent = "Microphone active. Speak now; press Stop when finished.";
      recognition.onresult = (event) => {
        let interim = "";
        for (let index = event.resultIndex; index < event.results.length; index++) {
          const transcript = event.results[index][0].transcript.trim();
          if (event.results[index].isFinal) {
            finalized += (finalized ? " " : "") + transcript;
          } else {
            interim += (interim ? " " : "") + transcript;
          }
        }
        const combined = [existing, finalized, interim].filter(Boolean).join(" ");
        $("ambient-note").value = combined.slice(0, 2000);
      };
      recognition.onerror = (event) => {
        state.voiceActive = false;
        $("voice-status").textContent = event.error === "not-allowed"
          ? "Microphone permission was denied. You can type a note instead."
          : "Speech recognition stopped: " + event.error;
        $("voice-start").disabled = false;
        $("voice-stop").disabled = true;
      };
      recognition.onend = () => {
        state.voiceActive = false;
        $("voice-start").disabled = false;
        $("voice-stop").disabled = true;
        $("voice-status").textContent = finalized
          ? "Transcript ready. Review and edit it before saving."
          : "Voice capture ended. No final transcript was returned.";
      };
      recognition.start();
    } catch (err) {
      state.voiceActive = false;
      $("voice-start").disabled = false;
      $("voice-stop").disabled = true;
      $("voice-status").textContent = "Could not start the microphone: " + err.message;
    }
  });
  $("voice-stop").addEventListener("click", () => {
    $("voice-status").textContent = "Stopping microphone and finalizing transcript…";
    stopVoiceCapture();
  });
}

async function submitAmbient(event) {
  event.preventDefault();
  if (!state.selected) {
    alert("Select a subject before logging context.");
    return;
  }
  const note = $("ambient-note").value.trim();
  if (!note) return;
  const button = $("ambient-submit");
  button.disabled = true;
  try {
    const response = await apiFetch("/api/ambient/events", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        subject_id: state.selected,
        timestamp: new Date().toISOString(),
        raw_text: note,
        consent_confirmed: $("ambient-consent").checked,
        allow_external_processing: $("ambient-external").checked
      })
    });
    const result = await response.json();
    if (!response.ok) {
      const detail = Array.isArray(result.detail) ? "Check the required consent and note fields." : (result.detail || "Context log failed");
      throw new Error(detail);
    }
    $("ambient-note").value = "";
    $("ambient-consent").checked = false;
    $("ambient-external").checked = false;
    await refreshAmbient();
  } catch (err) {
    alert(err.message);
  } finally {
    button.disabled = false;
  }
}

async function refresh() {
  try {
    const results = await Promise.all([
      apiFetch("/api/state").then(r => r.json()),
      apiFetch("/api/fleet").then(r => r.json()),
      apiFetch("/api/ledger?limit=60").then(r => r.json()),
      apiFetch("/api/ledger/verify").then(r => r.json())
    ]);
    const snapshot = results[0], fleet = results[1], ledger = results[2], verification = results[3];
    state.subjects = snapshot.subjects || [];
    if (!state.selected || !state.subjects.some(s => s.subject_id === state.selected)) {
      state.selected = state.subjects[0]?.subject_id || null;
    }
    const selected = state.subjects.find(s => s.subject_id === state.selected);
    if (selected) setMetrics(selected); else setRing(null);
    renderFleet(fleet);
    renderActions(ledger.events);
    await refreshProviders();
    renderLedger(ledger, verification);
    await refreshTimeline();
    await refreshAmbient();
    $("clock").textContent = new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
  } catch (err) { console.error("Axersa refresh failed", err); }
}
function renderLedger(data, verification) {
  const events = data.events || [];
  $("ledger-count").textContent = (verification.checked_events || 0) + " EVENTS";
  $("ledger-status").textContent = verification.valid ? "CHAIN VERIFIED" : "CHAIN ERROR";
  $("ledger-status").style.color = verification.valid ? "var(--mint)" : "var(--red)";
  $("ledger-head").textContent = (verification.head_hash || "GENESIS").slice(0, 24).toUpperCase();
  const rows = events.slice().reverse();
  $("ledger-rows").innerHTML = rows.length ? rows.map((e) => '<tr><td>#' + e.id + ' · ' + e.event_type +
    '</td><td>' + (e.subject_id || "—") + '</td><td><span class="origin-tag">' + e.source +
    '</span></td><td>' + timeLabel(e.recorded_at) + '</td><td>' + (e.event_hash || "").slice(0, 12) +
    '…</td><td class="integrity">✓ LINKED</td></tr>').join("") :
    '<tr><td colspan="6" class="empty-cell">Ledger is ready for incoming events.</td></tr>';
}
async function toggleDemo() {
  const button = $("demo-button");
  button.disabled = true;
  try {
    const running = button.dataset.running === "true";
    const response = await apiFetch(running ? "/api/demo/stop" : "/api/demo/start", {method:"POST"});
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Demo control failed");
    button.dataset.running = String(!running);
    button.innerHTML = running ? 'Start demo stream <span>↗</span>' : 'Stop demo stream <span>■</span>';
    $("mode-label").textContent = result.mode;
    await refresh();
  } catch (err) { alert(err.message); }
  finally { button.disabled = false; }
}
function connectSocket() {
  const protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const socket = new WebSocket(protocol + "//" + location.host + "/ws/live");
  state.socket = socket;
  socket.onopen = () => { $("connection-label").textContent = "CONNECTED"; $("connection-label").style.color = "var(--mint)"; };
  socket.onmessage = (event) => {
    try {
      const message = JSON.parse(event.data);
      if (message.mode) $("mode-label").textContent = message.mode;
      refresh();
    } catch (err) { console.error("invalid stream message", err); }
  };
  socket.onclose = () => {
    $("connection-label").textContent = "RECONNECTING";
    $("connection-label").style.color = "var(--gold)";
    setTimeout(connectSocket, 1600);
  };
  socket.onerror = () => socket.close();
}

function addCompanionMessage(role, message) {
  const root = $("companion-messages");
  const row = document.createElement("div");
  row.className = "companion-message " + role;
  const avatar = document.createElement("span");
  avatar.className = "message-avatar";
  avatar.textContent = role === "assistant" ? "A" : "Y";
  const body = document.createElement("p");
  body.textContent = message;
  row.append(avatar, body);
  root.append(row);
  root.scrollTop = root.scrollHeight;
}

function isCareDecisionPrompt(message) {
  return /\b(insulin|dose|dosage|medication|medicine|diagnos\w*|treatment|correction factor|hypoglyc\w*|hyperglyc\w*|emergency|what should i (eat|take|do)|should i (eat|take|change|do)|what do i do|how much (insulin|medicine)|change my (dose|insulin)|interpret.{0,35}(glucose|blood sugar|reading)|is this.{0,35}(safe|unsafe|dangerous|normal|low|high|urgent)|am i.{0,25}(safe|okay|ok)|does this.{0,35}(mean|look like))\b/i.test(message);
}

function localCompanionPreview(message) {
  if (isCareDecisionPrompt(message)) {
    return "I can help organize recorded information, but I can't diagnose, recommend treatment, or advise on food, medication, or insulin. For care decisions, use your established care plan and diabetes care team.";
  }
  const subject = state.subjects.find(item => item.subject_id === state.selected);
  if (!subject) {
    return "I don't have a selected signal record yet. Start the clearly labeled synthetic demo or connect an authorized source to explore the dashboard. Demo readings are fictional and are only for testing the interface.";
  }
  const glucose = subject.glucose || {};
  const wearable = subject.wearable || {};
  const observations = [];
  if (glucose.latest_mg_dl !== null && glucose.latest_mg_dl !== undefined) {
    observations.push("Latest glucose sample in this Axersa record: " + fmt(glucose.latest_mg_dl) + " mg/dL.");
  } else observations.push("No glucose sample is currently present in this record.");
  if (glucose.samples_2h !== null && glucose.samples_2h !== undefined) {
    observations.push("Samples counted in the recent two-hour window: " + fmt(glucose.samples_2h) + ".");
  }
  if (glucose.slope_mg_dl_min !== null && glucose.slope_mg_dl_min !== undefined) {
    observations.push("Recorded short-window slope: " + fmt(glucose.slope_mg_dl_min, 2) + " mg/dL per minute. This is a descriptive calculation, not a forecast.");
  }
  if (glucose.source) observations.push("Glucose source label: " + glucose.source + ".");
  if (wearable.heart_rate_bpm !== null && wearable.heart_rate_bpm !== undefined) {
    observations.push("Most recent wearable heart-rate field: " + fmt(wearable.heart_rate_bpm) + " bpm.");
  }
  if (wearable.hrv_ms !== null && wearable.hrv_ms !== undefined) {
    observations.push("Most recent wearable HRV field: " + fmt(wearable.hrv_ms, 1) + " ms.");
  }
  if (wearable.sleep_minutes !== null && wearable.sleep_minutes !== undefined) {
    observations.push("Recorded sleep duration: " + fmt(wearable.sleep_minutes) + " minutes.");
  }
  if (wearable.source) observations.push("Wearable source label: " + wearable.source + ".");
  if (String(glucose.source || "").toLowerCase() === "demo" || String(wearable.source || "").toLowerCase() === "demo") {
    observations.push("This record includes synthetic demo data, not a person's real device data.");
  }
  const missing = [];
  if (glucose.latest_mg_dl === null || glucose.latest_mg_dl === undefined) missing.push("glucose samples");
  if (wearable.sleep_minutes === null || wearable.sleep_minutes === undefined) missing.push("sleep summary");
  if (wearable.hrv_ms === null || wearable.hrv_ms === undefined) missing.push("HRV summary");
  if (!glucose.source && !wearable.source) missing.push("source attribution");
  const question = String(message || "").toLowerCase();
  if (question.includes("missing")) {
    observations.push("Fields not present in this snapshot: " + (missing.length ? missing.join(", ") : "none of the basic fields checked by this preview") + ".");
  }
  if (question.includes("source") || question.includes("connect")) {
    observations.push("Source labels describe the stored record only; they do not prove a live vendor connection.");
  }
  return "Here's what the current Axersa record contains:\n\n" + observations.join("\n") +
    "\n\nI'm in offline preview mode right now. These are stored observations and simple descriptive calculations, not a clinical interpretation or care recommendation.";
}

async function refreshCompanionStatus() {
  try {
    const response = await apiFetch("/api/companion/status");
    if (!response.ok) throw new Error("Companion status unavailable");
    const result = await response.json();
    state.companionRuntime = result;
    const pill = $("companion-runtime-status");
    if (result.connected) {
      pill.classList.remove("offline");
      pill.innerHTML = "<i></i> " + "MUSE · LOCAL";
      $("companion-runtime-detail").textContent = "Connected to " + (result.model || "local model") + ". Inference stays on this Axersa host.";
    } else {
      pill.classList.add("offline");
      pill.innerHTML = "<i></i> LOCAL PREVIEW";
      $("companion-runtime-detail").textContent = "Offline preview · deterministic summaries only; no model or cloud AI is connected.";
    }
  } catch (err) {
    state.companionRuntime = {connected:false};
    $("companion-runtime-status").classList.add("offline");
    $("companion-runtime-detail").textContent = "Local model status could not be checked. Offline preview remains available.";
  }
}

async function askCompanion(message) {
  const prompt = String(message || "").trim();
  if (!prompt) return;
  addCompanionMessage("user", prompt);
  $("companion-input").value = "";
  $("companion-send").disabled = true;
  let answer = "";
  try {
    const runtime = state.companionRuntime || {connected:false};
    if (runtime.connected && state.selected) {
      const response = await apiFetch("/api/companion/chat", {
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({subject_id:state.selected, message:prompt})
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Local model request failed");
      answer = result.answer;
    } else {
      answer = localCompanionPreview(prompt);
    }
  } catch (err) {
    answer = localCompanionPreview(prompt) + "\n\nThe local model request was unavailable, so I used the offline preview instead.";
  } finally {
    addCompanionMessage("assistant", answer);
    $("companion-send").disabled = false;
    $("companion-input").focus();
  }
}

function setupCompanion() {
  $("companion-form").addEventListener("submit", event => {
    event.preventDefault();
    askCompanion($("companion-input").value);
  });
  document.querySelectorAll("[data-companion-prompt]").forEach(button => {
    button.addEventListener("click", () => askCompanion(button.dataset.companionPrompt));
  });
}

async function launchDashboard() {
  const config = await apiFetch("/api/config").then(r => {
    if (!r.ok) throw new Error("Axersa configuration could not be loaded.");
    return r.json();
  });
  state.demoEnabled = Boolean(config.demo_enabled);
  $("demo-button").hidden = !state.demoEnabled;
  $("mode-label").textContent = config.mode || "LIVE INGEST";
  $("demo-button").addEventListener("click", toggleDemo);
  $("ambient-form").addEventListener("submit", submitAmbient);
  $("provider-refresh").addEventListener("click", refreshProviders);
  $("provider-subject").addEventListener("change", refreshProviders);
  $("logout-button").hidden = !state.authEnabled;
  if (state.authEnabled) {
    $("logout-button").addEventListener("click", async () => {
      await apiFetch("/api/auth/logout", {method:"POST"});
      window.location.reload();
    });
  }
  setupVoiceCapture();
  setupCompanion();
  const params = new URLSearchParams(window.location.search);
  const callbackSubject = params.get("subject_id");
  const connectedProvider = params.get("provider_connected");
  const providerError = params.get("provider_error");
  if (callbackSubject) $("provider-subject").value = callbackSubject;
  await refresh();
  await refreshCompanionStatus();
  if (callbackSubject || connectedProvider || providerError) await refreshProviders();
  connectSocket();
  setInterval(refresh, 15000);
  if (connectedProvider) {
    $("provider-connection-count").textContent = connectedProvider.toUpperCase() + " CONNECTED";
  }
  if (providerError) {
    $("provider-connection-count").textContent = "CONNECTION NOT COMPLETED";
  }
  if (callbackSubject || connectedProvider || providerError) {
    history.replaceState(null, "", window.location.pathname);
  }
}
async function init() {
  try {
    const authStatus = await fetch("/api/auth/status").then(r => r.json());
    state.authEnabled = Boolean(authStatus.auth_enabled);
    if (state.authEnabled) {
      const session = await fetch("/api/auth/me", {credentials:"same-origin"});
      if (!session.ok) {
        $("auth-overlay").hidden = false;
        $("auth-form").addEventListener("submit", async (event) => {
          event.preventDefault();
          const button = $("auth-submit");
          button.disabled = true;
          $("auth-status").textContent = "Checking credentials…";
          try {
            const response = await fetch("/api/auth/login", {
              method:"POST",
              credentials:"same-origin",
              headers:{"Content-Type":"application/json"},
              body:JSON.stringify({password:$("auth-password").value})
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Login failed");
            $("auth-overlay").hidden = true;
            $("auth-password").value = "";
            await launchDashboard();
          } catch (err) {
            $("auth-status").textContent = err.message;
          } finally {
            button.disabled = false;
          }
        });
        return;
      }
    }
    await launchDashboard();
  } catch (err) {
    console.error("Axersa startup failed", err);
    $("connection-label").textContent = "STARTUP ERROR";
    $("mode-label").textContent = err.message;
  }
}
init();
