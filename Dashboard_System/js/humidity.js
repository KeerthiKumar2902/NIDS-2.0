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
    data:{labels:[],datasets:[{data:[],borderColor:"#00f5d4",tension:.4,fill:true}]},
    options:{plugins:{legend:{display:false}},scales:{x:{type:"time"}}}
  });

  correlationChart=new Chart(correlationChartElem(),{
    type:"scatter",
    data:{datasets:[{data:[],backgroundColor:"#00f5d4"}]},
    options:{scales:{x:{title:{display:true,text:"°C"}},y:{title:{display:true,text:"%"}}}}
  });
}

const humidityChartElem=()=>document.getElementById("humidityChart");
const correlationChartElem=()=>document.getElementById("correlationChart");

function updateTrend(){
  if(humBuf.length<2) return;
  const diff = humBuf.at(-1)-humBuf.at(-2);
  document.getElementById("humidity-trend").innerHTML=
   `<div class="w-4 h-4 rounded-full ${diff>=0?'bg-green-400':'bg-red-400'} mr-2"></div>
    <span class="text-sm">${diff>=0?'Rising':'Falling'} (${Math.abs(diff).toFixed(1)}%)</span>`;
}

function updateComfort(h){
  const el=document.getElementById("comfort-index");
  if(h<30){el.textContent="DRY ZONE";el.style.color="#ff6b35";}
  else if(h<60){el.textContent="OPTIMAL";el.style.color="#00f5d4";}
  else{el.textContent="SATURATED";el.style.color="#8338ec";}
}

function handleAlerts(h){
  const box=document.getElementById("humidity-alert");
  const t=document.getElementById("alert-title");
  const m=document.getElementById("alert-message");
  box.className="bg-gray-800 p-4 rounded-xl border";

  if(h>80){box.classList.add("bg-cyan-900/20","border-cyan-400/30");t.textContent="HYDRO SATURATION";m.textContent="Condensation risk detected";}
  else if(h<30){box.classList.add("bg-orange-900/20","border-orange-400/30");t.textContent="DESICCATION ALERT";m.textContent="Low humidity zone detected";}
  else{box.classList.add("bg-purple-900/20","border-purple-400/30");t.textContent="SYSTEM NOMINAL";m.textContent="Hydro levels optimal";}
}
