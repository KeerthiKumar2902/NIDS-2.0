let tempChart;
let historyLoaded = false;
let tempBuffer = [];

document.addEventListener("DOMContentLoaded", () => {
  initChart();
  loadHistory();
  streamLive();
});

function loadHistory() {
  db.ref("history").limitToLast(60).once("value", snap => {
    snap.forEach(c => pushTemp(c.val()));
    historyLoaded = true;
  });
}

function streamLive() {
  db.ref("history").limitToLast(1).on("child_added", snap => {
    if (!historyLoaded) return;
    pushTemp(snap.val());
  });
}

function pushTemp(d) {
  if (!d || d.temp === undefined || !d.timestamp) return;

  const temp = parseFloat(d.temp);
  const time = luxon.DateTime.fromMillis(d.timestamp).toLocal();

  tempBuffer.push(temp);
  if (tempBuffer.length > 60) tempBuffer.shift();

  updateChart(temp, time);
  updateCurrent(temp);
  updateHistoricalStats();
  updateComfortLevel();
  updateThermalTrend();
  handleAlerts();
}

function initChart() {
  const ctx = document.getElementById("tempChart").getContext("2d");
  tempChart = new Chart(ctx, {
    type: "line",
    data: { labels: [], datasets: [{
      data: [],
      borderColor: "#ff6b35",
      backgroundColor: createGradient(ctx),
      tension: 0.4,
      fill: true,
      pointRadius: 3
    }]},
    options: {
      responsive: true,
      plugins:{ legend:{display:false} },
      scales:{ x:{type:"time"}, y:{title:{display:true,text:"°C"}}}
    }
  });
}

function updateChart(v, t) {
  tempChart.data.labels.push(t);
  tempChart.data.datasets[0].data.push(v);

  if (tempChart.data.labels.length > 60) {
    tempChart.data.labels.shift();
    tempChart.data.datasets[0].data.shift();
  }
  tempChart.update();
}

function updateCurrent(t){
  document.getElementById("current-temp").textContent = `${t.toFixed(1)}°C`;
  document.getElementById("last-updated").textContent = luxon.DateTime.now().toFormat("HH:mm:ss");
}

function updateHistoricalStats(){
  document.getElementById("max-temp").textContent = `${Math.max(...tempBuffer).toFixed(1)}°C`;
  document.getElementById("min-temp").textContent = `${Math.min(...tempBuffer).toFixed(1)}°C`;
}

// [UPDATED] Enterprise Server Room Terminology
function updateComfortLevel(){
  const t = tempBuffer[tempBuffer.length-1];
  const bar = document.getElementById("comfort-bar");
  const text = document.getElementById("comfort-level");

  if(t < 15){
    text.textContent = "❄️ Overcooling (Energy Waste)";
    bar.style.width = "20%"; bar.style.background="#00f5d4"; text.style.color="#00f5d4";
  } else if(t < 25){
    text.textContent = "✅ Optimal Efficiency";
    bar.style.width = "50%"; bar.style.background="#10b981"; text.style.color="#10b981";
  } else if(t < 30){
    text.textContent = "⚠️ High Load (AC Spooling)";
    bar.style.width = "75%"; bar.style.background="#ffc107"; text.style.color="#ffc107";
  } else if(t < 35){
    text.textContent = "🔥 Thermal Throttling Risk";
    bar.style.width = "90%"; bar.style.background="#ff6b35"; text.style.color="#ff6b35";
  } else {
    text.textContent = "🚨 CRITICAL OVERHEATING";
    bar.style.width = "100%"; bar.style.background="#dc2626"; text.style.color="#dc2626";
  }
}

// [UPDATED]
function updateThermalTrend(){
  if(tempBuffer.length < 2) return;
  const cur = tempBuffer.at(-1);
  const prev = tempBuffer.at(-2);
  const diff = cur - prev;
  document.getElementById("temp-trend").innerHTML =
    `<span class="${diff>0?'text-orange-400':'text-cyan-400'} font-mono">
     ${diff>0?'▲ RACK LOAD RISING':'▼ RACK LOAD FALLING'} (${Math.abs(diff).toFixed(1)}°C/sec)
     </span>`;
}

// [UPDATED] Enterprise Server Room Alerts
function handleAlerts(){
  const t = tempBuffer.at(-1);
  const box = document.getElementById("temp-alert");
  const title = document.getElementById("alert-title");
  const msg = document.getElementById("alert-message");

  box.className = "bg-gray-800 p-4 rounded-xl border transition-colors duration-300";

  if(t > 40){
    box.classList.add("bg-red-900/40","border-red-500");
    title.className = "font-bold tracking-wide text-red-400";
    title.textContent = "CRITICAL HARDWARE FAILURE IMMINENT";
    msg.textContent = "Server racks exceeding maximum operating temperature. Automated shutdown protocol recommended.";
  } else if(t > 30){
    box.classList.add("bg-orange-900/30","border-orange-500");
    title.className = "font-bold tracking-wide text-orange-400";
    title.textContent = "HVAC STRAIN DETECTED";
    msg.textContent = "Elevated heat levels detected. Please check primary cooling units.";
  } else {
    box.classList.add("bg-green-900/20","border-green-500/50");
    title.className = "font-bold tracking-wide text-green-400";
    title.textContent = "HARDWARE THERMALS NOMINAL";
    msg.textContent = "All server clusters operating safely within baseline temperatures.";
  }
}

function createGradient(ctx){
  const g = ctx.createLinearGradient(0,0,0,400);
  g.addColorStop(0,"rgba(255,107,53,.4)");
  g.addColorStop(1,"rgba(255,107,53,.05)");
  return g;
}