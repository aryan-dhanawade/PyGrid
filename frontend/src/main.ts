import {api} from "./api";
import "./style.css";

const app=document.querySelector<HTMLMainElement>("#app")!;
let selectedJob:string|null=null;
let timer:number|undefined;
const el=(id:string)=>document.getElementById(id)!;
function shell(){
  app.innerHTML=`
  <header><div><p class="eyebrow">DISTRIBUTED COMPUTING DEMO</p><h1>PyGrid</h1><p class="muted">A miniature MapReduce word-count engine</p></div><span class="pill">Coordinator online</span></header>
  <section class="panel"><h2>Submit a job</h2><form id="job-form"><label>Input file<select id="input"><option value="sample.txt">sample.txt</option><option value="large.txt">large.txt</option></select></label><label>Partitions<input id="partitions" type="number" min="1" max="128" value="8"></label><button>Run word count</button></form></section>
  <section class="grid"><div class="panel"><h2>Job overview</h2><div id="overview" class="muted">Submit a job to begin.</div></div><div class="panel"><h2>Workers</h2><div id="workers" class="muted">Loading workers…</div></div></section>
  <section class="panel"><h2>Tasks</h2><div class="table-wrap"><table><thead><tr><th>Partition</th><th>Task ID</th><th>Worker</th><th>Status</th><th>Attempts</th></tr></thead><tbody id="tasks"><tr><td colspan="5">No job selected</td></tr></tbody></table></div></section>
  <section class="panel"><h2>Final word counts</h2><div id="result" class="muted">Result appears when all tasks complete.</div></section>
  <p id="error" class="error" role="alert"></p>`;
  el("job-form").addEventListener("submit",async e=>{
    e.preventDefault(); showError("");
    try{const r=await api.submit((el("input") as HTMLSelectElement).value,Number((el("partitions") as HTMLInputElement).value));selectedJob=r.job_id; poll();}
    catch(err){showError(String(err));}
  });
}
function showError(message:string){el("error").textContent=message;}
function esc(s:string){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]!));}
async function poll(){
  if(!selectedJob)return;
  try{
    const [job,tasks,workers]=await Promise.all([api.job(selectedJob),api.tasks(selectedJob),api.workers()]);
    el("overview").innerHTML=`<p class="jobid">${job.id}</p><p><span class="status ${job.status.toLowerCase()}">${job.status}</span></p><p>${job.completed_tasks??0} / ${job.total_tasks??job.partition_count} tasks complete</p><div class="bar"><span style="width:${100*(job.completed_tasks??0)/(job.total_tasks??1)}%"></span></div>`;
    el("workers").innerHTML=workers.length?workers.map(w=>`<div class="worker"><b>${esc(w.worker_id)}</b><span class="status active">ACTIVE</span><small>${w.current_task_id?`Task ${esc(w.current_task_id.slice(0,8))}`:"Idle"}</small></div>`).join(""):"No active workers";
    el("tasks").innerHTML=tasks.map(t=>`<tr><td>${t.partition_id}</td><td class="mono">${t.id.slice(0,8)}</td><td>${esc(t.assigned_worker_id??"—")}</td><td><span class="status ${t.status.toLowerCase()}">${t.status}</span></td><td>${t.attempt_count}</td></tr>`).join("");
    if(job.status==="COMPLETED"){
      const r=await api.result(selectedJob);
      el("result").innerHTML=`<div class="stats"><div><b>${r.total_words}</b><small>Total words</small></div><div><b>${r.unique_words}</b><small>Unique words</small></div></div><div class="word-list">${Object.entries(r.result).sort((a,b)=>b[1]-a[1]).slice(0,30).map(([word,count])=>`<span>${esc(word)} <b>${count}</b></span>`).join("")}</div>`;
      if(timer)window.clearInterval(timer);timer=undefined;
    }else if(job.status==="FAILED"){showError(job.error_message??"Job failed");if(timer)window.clearInterval(timer);timer=undefined;}
    else if(!timer)timer=window.setInterval(()=>void poll(),1500);
  }catch(err){showError(String(err));}
}
shell();
void api.jobs().then(jobs=>{if(jobs.length){selectedJob=jobs[0].id;void poll();}}).catch(err=>showError(String(err)));
void api.workers().then(()=>{}).catch(()=>{});
