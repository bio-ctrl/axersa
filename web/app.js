const $ = (id) => document.getElementById(id);
const state = { subjects: [], selected: null, socket: null, demoEnabled: false };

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
    const selected = state.subjects.find((item) => item.subject_id === state.selected);
    setMetrics(selected);
    renderFleet(fleet);
    refreshTimeline();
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
    const result = await fetch("/api/timeline?subject_id=" + encodeURIComponent(state.selected));
    renderChart(await result.json());
  } catch (err) { console.error("timeline refresh failed", err); }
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
\nfunction renderScore(score) {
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
      fetch("/api/metabolic/score" + query).then(r => {
        if (!r.ok) throw new Error("Score request failed");
        return r.json();
      }),
      fetch("/api/ambient/events" + query + "&limit=6").then(r => {
        if (!r.ok) throw new Error("Ambient event request failed");
        return r.json();
      }),
      fetch("/api/metabolic/explanation" + query).then(r => {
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
    const response = await fetch("/api/ambient/events", {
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
      fetch("/api/state").then(r => r.json()),
      fetch("/api/fleet").then(r => r.json()),
      fetch("/api/ledger?limit=60").then(r => r.json()),
      fetch("/api/ledger/verify").then(r => r.json())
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
    const response = await fetch(running ? "/api/demo/stop" : "/api/demo/start", {method:"POST"});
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
async function init() {
  const config = await fetch("/api/config").then(r => r.json());
  state.demoEnabled = Boolean(config.demo_enabled);
  $("demo-button").hidden = !state.demoEnabled;
  $("mode-label").textContent = config.mode || "LIVE INGEST";
  $("demo-button").addEventListener("click", toggleDemo);
  $("ambient-form").addEventListener("submit", submitAmbient);
  await refresh();
  connectSocket();
  setInterval(refresh, 15000);
}
init();
