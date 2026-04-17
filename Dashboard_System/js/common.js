let lastESPTime = 0;
let lastSecurityState = null;

// ------------------ INIT ------------------

document.addEventListener("DOMContentLoaded", () => {
  // 1. ESP LIVE DATA (Sensors)
  db.ref("history")
    .limitToLast(1)
    .on("child_added", (snap) => {
      const d = snap.val();
      if (!d) return;

      if (d.temp !== undefined) updateMetric("temp", d.temp, "°C", [30, 40]);
      if (d.humid !== undefined)
        updateMetric("humidity", d.humid, "%", [40, 70]);
      if (d.aqi !== undefined) updateAQIMetric(d.aqi);

      // [UPGRADE] Log the exact millisecond we received the data locally
      // This makes the Latency Heartbeat 100% accurate during a DoS attack
      lastESPTime = Date.now();
    });

  // 2. ESP HEARTBEAT CHECK (Run every 1 second for smooth UI)
  setInterval(checkESPStatus, 1000);

  // 3. NIDS/NIPS LIVE SECURITY STATUS
  // [NEW] Reading from the newly structured "security" node
  db.ref("security").on("value", (snap) => {
    const d = snap.val();
    if (d) updateSecurityStatus(d);
  });

  // 4. FIREWALL ALERT LOGS
  db.ref("alerts")
    .limitToLast(15)
    .on("child_added", (snap) => {
      const d = snap.val();
      if (d) addAlertLog(d);
    });
});

// ------------------ [NEW] DYNAMIC HEARTBEAT STATUS ------------------

function checkESPStatus() {
  const heartbeatEl = document.getElementById("device-heartbeat");
  if (!heartbeatEl || !lastESPTime) return;

  // Calculate true latency
  const diff = Date.now() - lastESPTime;
  const latencySec = (diff / 1000).toFixed(1);

  // 0 to 5 seconds: ONLINE & HEALTHY
  if (diff < 7000) {
    heartbeatEl.className = "badge badge-green";
    heartbeatEl.innerHTML = `🟢 ONLINE & SECURE (Latency: <span id="ping-time">${latencySec}</span>s)`;
  }
  // 5 to 15 seconds: STRUGGLING (Being Flooded)
  else if (diff < 15000) {
    heartbeatEl.className = "badge badge-yellow";
    heartbeatEl.innerHTML = `🟡 STRUGGLING (Latency: <span id="ping-time">${latencySec}</span>s)`;
  }
  // > 15 seconds: OFFLINE (Knocked out)
  else {
    heartbeatEl.className = "badge badge-red";
    heartbeatEl.innerHTML = `🔴 OFFLINE (Latency: <span id="ping-time">${latencySec}</span>s)`;
  }
}

// ------------------ SENSOR CARDS ------------------

function updateMetric(metric, value, unit, thresholds) {
  const el = document.getElementById(`${metric}-value`);
  if (!el) return;

  const v = parseFloat(value);
  el.textContent = `${v.toFixed(1)}${unit}`;

  el.style.color =
    v > thresholds[1] ? "#ff6b35" : v > thresholds[0] ? "#8338ec" : "#00f5d4";
}

function updateAQIMetric(aqi) {
  const el = document.getElementById("airquality-value");
  if (!el) return;

  const v = parseFloat(aqi);
  el.textContent = `${v.toFixed(0)} AQI`;

  el.style.color = v > 200 ? "#ff6b35" : v > 100 ? "#8338ec" : "#00f5d4";
}

// ------------------ [UPDATED] SECURITY STATUS & NIPS PANEL ------------------

function updateSecurityStatus(d) {
  // Edge Gateway Card Elements
  const stateEl = document.getElementById("security-state");
  const attackEl = document.getElementById("security-attack");
  const ipEl = document.getElementById("security-ip");
  const actionEl = document.getElementById("security-action");
  const lightEl = document.getElementById("security-indicator");
  const timeEl = document.getElementById("security-updated");

  // Threat Intelligence Panel Elements
  const threatPanel = document.getElementById("threat-panel");
  const panelThreat = document.getElementById("panel-threat-type");
  const panelIp = document.getElementById("panel-attacker-ip");
  const panelAction = document.getElementById("panel-action-taken");

  if (!stateEl) return;

  // Extract from Firebase Schema
  const newState = d.status || "SECURE";
  const threatType = d.active_threat || "None";
  const attackerIp = d.attacker_ip || "None";
  const actionTaken = d.action_taken || "None";

  // Update Main Card Texts
  stateEl.textContent = newState;
  attackEl.textContent = threatType;
  if (ipEl) ipEl.textContent = attackerIp;
  if (actionEl) actionEl.textContent = actionTaken;

  // 🔊 AUDIO NOTIFICATIONS (Trigger only on state changes)
  if (lastSecurityState && newState !== lastSecurityState) {
    if (newState === "DANGER") {
      document
        .getElementById("alert-sound")
        .play()
        .catch(() => {});
      if (navigator.vibrate) navigator.vibrate([200, 100, 200]);
    } else if (newState === "SECURE") {
      document
        .getElementById("secure-sound")
        .play()
        .catch(() => {});
    }
  }
  lastSecurityState = newState;

  // 🎨 UI STATE LOGIC (The Visual Magic)
  if (newState === "DANGER") {
    // 1. Turn Gateway Card Red
    stateEl.style.color = "#ff6b35";
    lightEl.style.background = "#dc2626";
    lightEl.classList.add("animate-pulse");

    // 2. UNHIDE The Massive Threat Panel
    if (threatPanel) threatPanel.classList.remove("hidden");
    if (panelThreat) panelThreat.textContent = threatType;
    if (panelIp) panelIp.textContent = attackerIp;
    if (panelAction) panelAction.textContent = actionTaken;
  } else {
    // 1. Return Gateway Card to Green/Cyan
    stateEl.style.color = "#00f5d4";
    lightEl.style.background = "#16a34a";
    lightEl.classList.remove("animate-pulse");

    // 2. HIDE The Threat Panel
    if (threatPanel) threatPanel.classList.add("hidden");
  }

  // Update Timestamp
  // New (Shows Date and Time)
  if (d.timestamp) {
    timeEl.textContent =
      "Last updated: " + new Date(d.timestamp * 1000).toLocaleString();
  }
}

// ------------------ ALERT LOGS ------------------

function addAlertLog(d) {
  const box = document.getElementById("alert-logs");
  if (!box) return;

  if (box.children.length > 14) {
    box.removeChild(box.lastChild);
  }

  const div = document.createElement("div");
  div.className = "bg-gray-800 border border-red-400/30 rounded-lg p-3 text-sm";

  // New (Shows Date and Time)
  const time = d.timestamp
    ? new Date(d.timestamp * 1000).toLocaleString()
    : "--";

  div.innerHTML = `
    <p class="text-red-400 font-semibold">${d.type || "ALERT"} 
       <span class="text-gray-400 text-xs ml-2">${time}</span></p>
    <p class="text-gray-300">${d.message || ""}</p>
    <p class="text-xs text-red-300 mt-1">Severity: ${d.severity || "HIGH"}</p>
  `;

  box.prepend(div);
}
