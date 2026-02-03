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
  document.getElementById("last-updated").textContent =
    luxon.DateTime.now().toFormat("HH:mm:ss");
}

function updateHistoricalStats(){
  document.getElementById("max-temp").textContent =
    `${Math.max(...tempBuffer).toFixed(1)}°C`;
  document.getElementById("min-temp").textContent =
    `${Math.min(...tempBuffer).toFixed(1)}°C`;
}

function updateComfortLevel(){
  const t = tempBuffer[tempBuffer.length-1];
  const bar = document.getElementById("comfort-bar");
  const text = document.getElementById("comfort-level");

  if(t < 10){
    text.textContent = "❄️ Freezing";
    bar.style.width = "10%"; bar.style.background="#00f5d4"; text.style.color="#00f5d4";
  } else if(t < 20){
    text.textContent = "😌 Cool";
    bar.style.width = "30%"; bar.style.background="#00f5d4"; text.style.color="#00f5d4";
  } else if(t < 28){
    text.textContent = "😊 Optimal";
    bar.style.width = "60%"; bar.style.background="#10b981"; text.style.color="#10b981";
  } else if(t < 35){
    text.textContent = "😓 Warm";
    bar.style.width = "80%"; bar.style.background="#ff6b35"; text.style.color="#ff6b35";
  } else {
    text.textContent = "🔥 Hot";
    bar.style.width = "100%"; bar.style.background="#dc2626"; text.style.color="#dc2626";
  }
}

function updateThermalTrend(){
  if(tempBuffer.length < 2) return;
  const cur = tempBuffer.at(-1);
  const prev = tempBuffer.at(-2);
  const diff = cur - prev;
  document.getElementById("temp-trend").innerHTML =
    `<span class="${diff>0?'text-orange-400':'text-cyan-400'}">
     ${diff>0?'▲ Rising':'▼ Falling'} (${Math.abs(diff).toFixed(1)}°C)
     </span>`;
}

function handleAlerts(){
  const t = tempBuffer.at(-1);
  const box = document.getElementById("temp-alert");
  const title = document.getElementById("alert-title");
  const msg = document.getElementById("alert-message");

  box.className = "bg-gray-800 p-4 rounded-xl border";

  if(t > 40){
    box.classList.add("bg-red-900/20","border-red-400/30");
    title.textContent = "CRITICAL THERMAL LEVEL";
    msg.textContent = "Emergency high temperature!";
  } else if(t > 35){
    box.classList.add("bg-orange-900/20","border-orange-400/30");
    title.textContent = "HIGH TEMPERATURE WARNING";
    msg.textContent = "Heat levels elevated.";
  } else {
    box.classList.add("bg-purple-900/20","border-purple-400/30");
    title.textContent = "NORMAL TEMPERATURE";
    msg.textContent = "Thermal levels nominal.";
  }
}

function createGradient(ctx){
  const g = ctx.createLinearGradient(0,0,0,400);
  g.addColorStop(0,"rgba(255,107,53,.4)");
  g.addColorStop(1,"rgba(255,107,53,.05)");
  return g;
}
