let appState={glucose:112,battery:86,simulator_active:true,alerts:[],history:[]};
let chartPoints=[112,108,116,104,119,111], chartLabels=["-5","-4","-3","-2","-1","Now"];
const $=id=>document.getElementById(id);
function drawChart(){
 const canvas=$("glucose-chart"); if(!canvas)return;
 const ctx=canvas.getContext("2d"),w=canvas.clientWidth,h=canvas.clientHeight,dpr=window.devicePixelRatio||1;
 canvas.width=w*dpr;canvas.height=h*dpr;ctx.scale(dpr,dpr);ctx.clearRect(0,0,w,h);
 const pad={l:35,r:12,t:12,b:25},cw=w-pad.l-pad.r,ch=h-pad.t-pad.b;
 ctx.font="9px Arial";ctx.fillStyle="#91a0b1";ctx.strokeStyle="#edf1f5";ctx.lineWidth=1;
 [60,100,140,180].forEach(v=>{let y=pad.t+(180-v)/120*ch;ctx.beginPath();ctx.moveTo(pad.l,y);ctx.lineTo(w-pad.r,y);ctx.stroke();ctx.fillText(v,pad.l-25,y+3)});
 let pts=chartPoints.map((v,i)=>({x:pad.l+i*cw/Math.max(chartPoints.length-1,1),y:pad.t+(180-v)/120*ch}));
 if(pts.length>1){ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.strokeStyle="#3184dc";ctx.lineWidth=2.5;ctx.stroke();ctx.lineTo(pts[pts.length-1].x,pad.t+ch);ctx.lineTo(pts[0].x,pad.t+ch);ctx.closePath();ctx.fillStyle="rgba(49,132,220,.09)";ctx.fill()}
 pts.forEach((p,i)=>{ctx.beginPath();ctx.arc(p.x,p.y,3.5,0,Math.PI*2);ctx.fillStyle="#3184dc";ctx.fill();ctx.fillStyle="#91a0b1";ctx.fillText(chartLabels[i]||"",p.x-8,h-6)});
}
function updateUI(s){
 appState=s;$("glucose-value").textContent=s.glucose;$("monitor-value").textContent=s.glucose;
 $("battery-value").textContent=s.battery;$("device-battery").textContent=s.battery+"%";$("battery-bar").style.width=s.battery+"%";
 $("sim-status").textContent=s.simulator_active?"Active":"Paused";$("sim-status").style.color=s.simulator_active?"#16845b":"#c17b26";
 $("pause-btn").innerHTML=s.simulator_active?"Ⅱ &nbsp; Pause simulator":"▶ &nbsp; Resume simulator";
 $("connection-text").textContent=s.simulator_active?"Demo environment running":"Simulation paused";
 renderHistory();renderAlerts();renderRecent();
}
async function api(path,method="GET",body=null){
 const opts={method,headers:{"Content-Type":"application/json"}};
 if(body)opts.body=JSON.stringify(body);
 const res=await fetch(path,opts);if(!res.ok)throw new Error("Server request failed");return res.json();
}
async function load(){try{updateUI(await api("/api/status"));}catch(e){console.error(e);}}
async function sample(){try{let r=await api("/api/sample","POST");updateUI(r.state);if(!r.ok)toast(r.message);else{chartPoints.push(r.state.glucose);chartLabels.push("Now");if(chartPoints.length>7){chartPoints.shift();chartLabels.shift()}drawChart()}}catch(e){toast("Could not contact the local application server.")}}
async function toggle(){try{let r=await api("/api/toggle","POST",{active:!appState.simulator_active});updateUI(r.state)}catch(e){toast("Could not update simulator state.")}}
async function createAlert(){try{let r=await api("/api/alert","POST");updateUI(r.state)}catch(e){toast("Could not create alert.")}}
function renderHistory(){
 let rows=appState.history||[];$("history-table").innerHTML=rows.length?rows.map(x=>`<tr><td>${x.time}</td><td><b>${x.value} mg/dL</b></td><td>Simulated / fictional</td></tr>`).join(""):'<tr><td colspan="3">No new samples yet. Select Generate sample to begin.</td></tr>';
}
function renderAlerts(){
 let list=appState.alerts||[];$("all-alerts").innerHTML=list.length?list.map(a=>`<div class="alert-item"><div class="alert-icon">⚑</div><div><p>${escapeHtml(a.message)}</p><small>${a.time} · Demonstration notification</small></div></div>`).join(""):'<p class="activity-item">No notifications yet.</p>';
}
function renderRecent(){
 let list=(appState.alerts||[]).slice(0,3);$("recent-activity").innerHTML=list.map(a=>`<div class="activity-item"><i class="activity-dot"></i><div><p>${escapeHtml(a.message)}</p><small>${a.time}</small></div></div>`).join("");
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function toast(msg){let el=document.createElement("div");el.className="toast";el.textContent=msg;document.body.appendChild(el);setTimeout(()=>el.remove(),2800)}
function showPage(page){
 document.querySelectorAll(".page").forEach(p=>p.classList.remove("show"));$(page).classList.add("show");
 document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
 const names={dashboard:"Dashboard",monitor:"Glucose monitor",device:"Device status",alerts:"Alerts & notifications",about:"About project"};$("page-title").textContent=names[page];
 if(page==="dashboard")setTimeout(drawChart,40);
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
document.querySelectorAll("[data-goto]").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.goto)));
$("refresh-btn").addEventListener("click",sample);$("monitor-refresh").addEventListener("click",sample);
$("pause-btn").addEventListener("click",toggle);$("alert-btn").addEventListener("click",createAlert);$("alert-page-btn").addEventListener("click",createAlert);
function clock(){$("clock").textContent=new Date().toLocaleString([], {dateStyle:"medium",timeStyle:"short"})}
clock();setInterval(clock,15000);load();window.addEventListener("resize",drawChart);
