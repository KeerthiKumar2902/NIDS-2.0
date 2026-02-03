let aqiChart;
let historyLoaded = false;
let aqiBuf = [];

document.addEventListener("DOMContentLoaded", () => {
  initChart();
  loadHistory();
  streamLive();
});

function loadHistory() {
  db.ref("history").limitToLast(60).once("value", snap => {
    snap.forEach(c => pushAQI(c.val()));
    historyLoaded = true;
  });
}

function streamLive() {
  db.ref("history").limitToLast(1).on("child_added", snap => {
    if (!historyLoaded) return;
    pushAQI(snap.val());
  });
}

function pushAQI(d) {
  if (!d || d.aqi === undefined || !d.timestamp) return;

  const aqi = parseFloat(d.aqi);
  const time = luxon.DateTime.fromMillis(d.timestamp).toLocal();

  aqiBuf.push(aqi);
  if (aqiBuf.length > 60) aqiBuf.shift();

  // --- Chart ---
  aqiChart.data.labels.push(time);
  aqiChart.data.datasets[0].data.push(aqi);
  if (aqiChart.data.labels.length > 60) {
    aqiChart.data.labels.shift();
    aqiChart.data.datasets[0].data.shift();
  }

  aqiChart.data.datasets[0].backgroundColor =
    aqiChart.data.datasets[0].data.map(v =>
      v > 200 ? "#ff6b35" : v > 100 ? "#8338ec" : "#00f5d4"
    );

  aqiChart.update();

  // --- Current AQI ---
  document.getElementById("current-aqi").textContent = `${aqi} AQI`;
  document.getElementById("last-updated").textContent =
    luxon.DateTime.now().toFormat("HH:mm:ss");

  // --- Peak Contamination (LEGACY RESTORED) ---
  const maxAQI = Math.max(...aqiBuf);
  document.getElementById("max-aqi").textContent = maxAQI;
  document.getElementById("primary-pollutant").textContent =
    getPrimaryPollutant(maxAQI);

  // --- Environmental Matrix (legacy feature) ---
  if (d.temp !== undefined)
    document.getElementById("current-temp").textContent =
      `${parseFloat(d.temp).toFixed(1)}°C`;

  if (d.humid !== undefined)
    document.getElementById("current-humidity").textContent =
      `${parseFloat(d.humid).toFixed(1)}%`;

  // --- Health + Alerts ---
  updateHealthImpact(aqi);
  handleAqiAlerts(aqi);
}

/* ---------- LEGACY FUNCTIONS RESTORED ---------- */

function getPrimaryPollutant(aqi) {
  if (aqi > 200) return "PM2.5 & Smoke";
  if (aqi > 150) return "Ozone (O₃)";
  if (aqi > 100) return "Nitrogen Dioxide (NO₂)";
  if (aqi > 50) return "Pollen & Dust";
  return "Particulates (PM10)";
}

function updateHealthImpact(aqi) {
  const el = document.getElementById("health-impact");
  if (aqi <= 60) {
    el.textContent = "GREEN ZONE";
    el.style.color = "#00f5d4";
  } else if (aqi <= 150) {
    el.textContent = "YELLOW ZONE";
    el.style.color = "#FFD700";
  } else if (aqi <= 300) {
    el.textContent = "RED ZONE";
    el.style.color = "#ff6b35";
  } else {
    el.textContent = "BLACK ZONE";
    el.style.color = "#dc2626";
  }
}

function handleAqiAlerts(aqi) {
  const box = document.getElementById("aqi-alert");
  const t = document.getElementById("aqi-alert-title");
  const m = document.getElementById("aqi-alert-message");

  box.className = "bg-gray-800 p-4 rounded-xl border";

  if (aqi > 200) {
    box.classList.add("bg-red-900/20", "border-red-400/30");
    t.textContent = "BLACK ALERT";
    m.textContent = "Critical atmospheric contamination – Avoid outdoors!";
  } else if (aqi > 100) {
    box.classList.add("bg-orange-900/20", "border-orange-400/30");
    t.textContent = "RED ALERT";
    m.textContent = "Hazardous air quality – Sensitive groups take care!";
  } else {
    box.classList.add("bg-purple-900/20", "border-purple-400/30");
    t.textContent = "ATMOS NOMINAL";
    m.textContent = "Air quality within acceptable parameters";
  }
}

/* ---------- Chart ---------- */

function initChart() {
  aqiChart = new Chart(document.getElementById("aqiChart"), {
    type: "bar",
    data: { labels: [], datasets: [{ data: [], backgroundColor: "#8338ec" }] },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        x: { type: "time" },
        y: { title: { display: true, text: "AQI" } }
      }
    }
  });
}
