let lastESPTime = 0;
let lastSecurityState = null;

// ------------------ INIT ------------------

document.addEventListener("DOMContentLoaded", () => {

  // ESP LIVE DATA
  db.ref("history").limitToLast(1).on("child_added", snap => {
    const d = snap.val();
    if (!d) return;

    if (d.temp !== undefined) updateMetric("temp", d.temp, "°C", [30, 40]);
    if (d.humid !== undefined) updateMetric("humidity", d.humid, "%", [40, 70]);
    if (d.aqi !== undefined) updateAQIMetric(d.aqi);

    if (d.timestamp) lastESPTime = d.timestamp;
  });

  // ESP ONLINE CHECK
  setInterval(checkESPStatus, 5000);

  // NIDS LIVE STATUS
  db.ref("nids_status").on("value", snap => {
    const d = snap.val();
    if (d) updateSecurityStatus(d);
  });

  // ALERT LOGS
  db.ref("alerts").limitToLast(15).on("child_added", snap => {
    const d = snap.val();
    if (d) addAlertLog(d);
  });

});

// ------------------ ESP STATUS ------------------

function checkESPStatus() {
  const el = document.getElementById("system-status");
  if (!el) return;

  if (!lastESPTime) {
    el.innerHTML = '<span class="text-gray-400 animate-pulse">●</span> WAITING';
    return;
  }

  const diff = Date.now() - lastESPTime;

  if (diff < 15000) {
    el.innerHTML = '<span class="text-green-400 animate-pulse">●</span> LIVE';
  } else {
    el.innerHTML = '<span class="text-red-400 animate-pulse">●</span> OFFLINE';
  }
}

// ------------------ SENSOR CARDS ------------------

function updateMetric(metric, value, unit, thresholds) {
  const el = document.getElementById(`${metric}-value`);
  if (!el) return;

  const v = parseFloat(value);
  el.textContent = `${v.toFixed(1)}${unit}`;

  el.style.color =
    v > thresholds[1] ? "#ff6b35" :
    v > thresholds[0] ? "#8338ec" :
    "#00f5d4";
}

function updateAQIMetric(aqi) {
  const el = document.getElementById("airquality-value");
  if (!el) return;

  const v = parseFloat(aqi);
  el.textContent = `${v.toFixed(0)} AQI`;

  el.style.color =
    v > 200 ? "#ff6b35" :
    v > 100 ? "#8338ec" :
    "#00f5d4";
}

// ------------------ SECURITY STATUS ------------------

function updateSecurityStatus(d) {
  const stateEl = document.getElementById("security-state");
  const attackEl = document.getElementById("security-attack");
  const lightEl = document.getElementById("security-indicator");
  const timeEl = document.getElementById("security-updated");

  if (!stateEl) return;

  const newState = d.system_status || "UNKNOWN";
  stateEl.textContent = newState;
  attackEl.textContent = d.attack_type || "Normal";

  // 🔊 SOUND + 📳 VIBRATION (STATE CHANGE ONLY)
  if (lastSecurityState && newState !== lastSecurityState) {
    if (newState === "DANGER") {
      document.getElementById("alert-sound").play().catch(()=>{});
      if (navigator.vibrate) navigator.vibrate([200,100,200]);
    } else if (newState === "SECURE") {
      document.getElementById("secure-sound").play().catch(()=>{});
    }
  }

  lastSecurityState = newState;

  // 🎨 UI STATE
  if (newState === "DANGER") {
    stateEl.style.color = "#ff6b35";
    lightEl.style.background = "#dc2626";
    lightEl.classList.add("animate-pulse");
  } else {
    stateEl.style.color = "#00f5d4";
    lightEl.style.background = "#16a34a";
    lightEl.classList.remove("animate-pulse");
  }

  if (d.timestamp) {
    timeEl.textContent =
      "Last updated: " +
      new Date(d.timestamp * 1000).toLocaleTimeString();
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
  div.className =
    "bg-gray-800 border border-red-400/30 rounded-lg p-3 text-sm";

  const time = d.timestamp
    ? new Date(d.timestamp * 1000).toLocaleTimeString()
    : "--";

  div.innerHTML = `
    <p class="text-red-400 font-semibold">${d.type || "ALERT"} 
       <span class="text-gray-400 text-xs ml-2">${time}</span></p>
    <p class="text-gray-300">${d.message || ""}</p>
    <p class="text-xs text-red-300 mt-1">Severity: ${d.severity || "HIGH"}</p>
  `;

  box.prepend(div);
}
