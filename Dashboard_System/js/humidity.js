let humidityChart, correlationChart;
let historyLoaded=false;
let humBuf=[], tempBuf=[];

document.addEventListener("DOMContentLoaded",()=>{
  initCharts();
  loadHistory();
  streamLive();
});

function loadHistory(){
  db.ref("history").limitToLast(60).once("value",snap=>{
    snap.forEach(c=>pushData(c.val()));
    historyLoaded=true;
  });
}

function streamLive(){
  db.ref("history").limitToLast(1).on("child_added",snap=>{
    if(!historyLoaded) return;
    pushData(snap.val());
  });
}

function pushData(d){
  if(!d || d.humid===undefined || !d.timestamp) return;

  const h = parseFloat(d.humid);
  const t = d.temp!==undefined?parseFloat(d.temp):null;
  const time = luxon.DateTime.fromMillis(d.timestamp).toLocal();

  humBuf.push(h); if(humBuf.length>60) humBuf.shift();
  if(t!==null){ tempBuf.push(t); if(tempBuf.length>60) tempBuf.shift(); }

  humidityChart.data.labels.push(time);
  humidityChart.data.datasets[0].data.push(h);
  if(humidityChart.data.labels.length>60){
    humidityChart.data.labels.shift();
    humidityChart.data.datasets[0].data.shift();
  }
  humidityChart.update();

  if(t!==null){
    correlationChart.data.datasets[0].data.push({x:t,y:h});
    if(correlationChart.data.datasets[0].data.length>60)
      correlationChart.data.datasets[0].data.shift();
    correlationChart.update();
  }

  document.getElementById("current-humidity").textContent=`${h.toFixed(1)}%`;
  document.getElementById("last-updated").textContent=luxon.DateTime.now().toFormat("HH:mm:ss");

  document.getElementById("avg-humidity").textContent =
    (humBuf.reduce((a,b)=>a+b,0)/humBuf.length).toFixed(1)+"%";

  updateTrend();
  updateComfort(h);
  handleAlerts(h);
}

function initCharts(){
  humidityChart=new Chart(humidityChartElem(),{
    type:"line",
    data:{labels:[],datasets:[{data:[],borderColor:"#00f5d4",tension:.4,fill:true, backgroundColor: "rgba(0, 245, 212, 0.1)"}]},
    options:{plugins:{legend:{display:false}},scales:{x:{type:"time"}, y:{title:{display:true,text:"Relative Humidity %"}}}}
  });

  correlationChart=new Chart(correlationChartElem(),{
    type:"scatter",
    data:{datasets:[{data:[],backgroundColor:"#00f5d4", borderColor: "#00f5d4"}]},
    options:{plugins:{legend:{display:false}}, scales:{x:{title:{display:true,text:"Temp (°C)"}},y:{title:{display:true,text:"Humidity (%)"}}}}
  });
}

const humidityChartElem=()=>document.getElementById("humidityChart");
const correlationChartElem=()=>document.getElementById("correlationChart");

// [UPDATED] Enterprise Terminology
function updateTrend(){
  if(humBuf.length<2) return;
  const diff = humBuf.at(-1)-humBuf.at(-2);
  document.getElementById("humidity-trend").innerHTML=
   `<div class="w-4 h-4 rounded-full ${diff>=0?'bg-cyan-400':'bg-purple-400'} mr-2"></div>
    <span class="text-sm font-mono text-gray-300">${diff>=0?'▲ MOISTURE RISING':'▼ MOISTURE FALLING'} (${Math.abs(diff).toFixed(1)}%/sec)</span>`;
}

// [UPDATED] Data Center Hardware Safety Diagnostics
function updateComfort(h){
  const el=document.getElementById("comfort-index");
  if(h<30){
      el.innerHTML="<i class='fas fa-bolt'></i> HIGH ESD RISK";
      el.style.color="#ff6b35";
  }
  else if(h<=60){
      el.innerHTML="<i class='fas fa-check-circle'></i> OPTIMAL";
      el.style.color="#00f5d4";
  }
  else{
      el.innerHTML="<i class='fas fa-water'></i> CONDENSATION RISK";
      el.style.color="#8338ec";
  }
}

// [UPDATED] Enterprise Server Room Alerts
function handleAlerts(h){
  const box=document.getElementById("humidity-alert");
  const t=document.getElementById("alert-title");
  const m=document.getElementById("alert-message");
  box.className="bg-gray-800 p-4 rounded-xl border transition-colors duration-300";

  // Data centers keep RH between 40% and 60%. Over 60% causes condensation shorts. Under 30% causes static shocks.
  if(h>60){
      box.classList.add("bg-purple-900/40","border-purple-500");
      t.className="font-bold tracking-wide text-purple-400";
      t.textContent="HARDWARE CONDENSATION ALERT";
      m.textContent="Moisture levels exceeding safe thresholds. High risk of electrical shorts on server motherboards.";
  }
  else if(h<30){
      box.classList.add("bg-orange-900/30","border-orange-500");
      t.className="font-bold tracking-wide text-orange-400";
      t.textContent="ELECTROSTATIC DISCHARGE WARNING";
      m.textContent="Ambient air is too dry. Extreme risk of static electricity permanently damaging microcontrollers.";
  }
  else{
      box.classList.add("bg-cyan-900/20","border-cyan-500/50");
      t.className="font-bold tracking-wide text-cyan-400";
      t.textContent="ENVIRONMENTAL MOISTURE NOMINAL";
      m.textContent="Server room humidity maintained at safe operating levels. No hardware threat detected.";
  }
}