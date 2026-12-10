"use strict";
const $=id=>document.getElementById(id);
const state={datasets:[],supported:[],jobs:[],offset:0,limit:20,selected:new Set(),current:null,refreshing:false,submitting:false,retry:null,resultVersion:0};
const control=new Set(["SPY","QQQ","EqualWeight"]);
function el(tag,text,cls){const node=document.createElement(tag);if(text!==undefined&&text!==null)node.textContent=String(text);if(cls)node.className=cls;return node;}
function clear(id){const n=$(id);n.replaceChildren();return n;}
function show(id,visible){$(id).hidden=!visible;}
function message(text,error=false){const n=$("notice");n.textContent=text;n.className=error?"error":"";}
function fmt(v,digits=2){return typeof v==="number"&&Number.isFinite(v)?v.toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits}):"—";}
const pct=v=>typeof v==="number"?fmt(v)+"%":"—";
const money=v=>typeof v==="number"?"$"+fmt(v):"—";
async function api(path,body,key){
  const options={credentials:"same-origin",cache:"no-store"};
  if(body!==undefined){options.method="POST";options.headers={"Content-Type":"application/json"};options.body=JSON.stringify(body);if(key)options.headers["Idempotency-Key"]=key;}
  const res=await fetch("/v1/"+path,options);
  let data;try{data=await res.json();}catch{throw new Error("Invalid API response ("+res.status+")");}
  if(!res.ok)throw new Error(data.error||"HTTP "+res.status);
  return data;
}
function button(text,fn){const b=el("button",text);b.type="button";b.addEventListener("click",async()=>{b.disabled=true;try{await fn();}catch(e){message(e.message,true);}finally{b.disabled=false;}});return b;}
function table(parent,columns,rows){
  const wrap=el("div",null,"table-wrap"),t=el("table"),head=el("thead"),tr=el("tr");
  for(const name of columns)tr.append(el("th",name));head.append(tr);t.append(head);
  const body=el("tbody");
  for(const row of rows){const r=el("tr");for(const value of row){const cell=el("td");if(value instanceof Node)cell.append(value);else cell.textContent=value??"—";r.append(cell);}body.append(r);}
  if(!rows.length){const r=el("tr"),c=el("td","No records");c.colSpan=columns.length;r.append(c);body.append(r);}
  t.append(body);wrap.append(t);parent.append(wrap);return wrap;
}
function heading(parent,text){parent.append(el("h3",text));}
function choices(select,values){const old=select.value;select.replaceChildren();for(const [v,label] of values){const o=el("option",label);o.value=v;select.append(o);}if(values.some(x=>x[0]===old))select.value=old;}
function renderStrategies(data){
  state.supported=data.supported||[];$("stat-strategies").textContent=state.supported.length;
  const body=clear("strategy-rows"),rows=data.definitions?.strategies||[];
  for(const s of rows){const r=el("tr");for(const v of [s.id,s.score||"Portfolio ensemble",s.allocation,pct(typeof s.reported_cagr==="number"?100*s.reported_cagr:null)])r.append(el("td",v??"—"));body.append(r);}
  if(!rows.length){const r=el("tr"),c=el("td","No catalog definitions");c.colSpan=4;r.append(c);body.append(r);}
  builder();
}
function renderDatasets(data){
  state.datasets=data.datasets||[];$("stat-datasets").textContent=state.datasets.length;
  $("stat-ready").textContent=state.datasets.filter(d=>d.ready).length+" with approved manifest pins";
  const n=clear("dataset-cards");
  for(const d of state.datasets){const a=el("article");a.append(el("small",d.kind),el("strong",d.label),el("p",d.id,"muted"),el("p",d.ready?"Manifest pins ready":"Unavailable / unauthorized",d.ready?"":"error"));if(d.ready)a.append(button("Inspect quality",()=>inspectDataset(d.id)));n.append(a);}
  if(!state.datasets.length)n.append(el("p","No datasets registered. Ask the operator to register authorized snapshots.","muted"));
  builder();
}
async function inspectDataset(id){
  const d=await api("datasets/"+encodeURIComponent(id)),p=clear("dataset-detail");show("dataset-detail",true);
  heading(p,d.id+" / "+d.kind);
  p.append(el("p",d.note||""),el("p","Quality: "+(d.validation_status||d.source_kind||"Not reported")+" · "+(d.error_count??"—")+" errors · "+(d.warning_count??"—")+" warnings"));
  if(d.first_date)p.append(el("p",d.first_date+" → "+d.last_date+" · "+d.price_series+" price series"));
  if(d.tables)table(p,["Table","Rows"],d.tables.map(t=>[t.table,fmt(t.rows,0)]));
  heading(p,"Pinned manifests");table(p,["Artifact","SHA-256"],Object.entries(d.fingerprints||{}));
}
function builder(){
  const k=$("kind").value,expected={parity:"core",robustness:"core",benchmark:"benchmark",independent:"independent"}[k];
  const datasets=state.datasets.filter(d=>d.ready&&d.kind===expected);
  choices($("dataset"),datasets.map(d=>[d.id,d.label+" ("+d.id+")"]));
  const strategies=state.supported.filter(s=>k!=="robustness"||!control.has(s));
  choices($("strategy"),strategies.map(s=>[s,s]).concat([["all","All supported candidates"]]));
  show("strategy-field",k==="parity"||k==="robustness");show("start-field",k==="benchmark"||k==="parity");show("end-field",k==="benchmark"||k==="parity");show("fee-field",k==="parity");
  for(const field of ["random","bootstrap","seed"])show(field+"-field",k==="robustness");
  $("submit").disabled=state.submitting||!datasets.length;
  $("builder-note").textContent=!datasets.length?"No ready dataset for this mode.":k==="independent"?"Uses the operator's frozen plan.":k==="robustness"?"Fixed 2013–2025 protocol.":"Results are historical research, not forecasts.";
}
function jobLabel(j){return j.request.kind+(j.request.strategy?" / "+j.request.strategy:"");}
function renderJobs(data){
  state.jobs=data.jobs||[];$("stat-active").textContent=state.jobs.filter(j=>["queued","running"].includes(j.state)).length;
  const p=clear("job-rows");
  for(const j of state.jobs){
    const row=el("tr"),check=el("input");check.type="checkbox";check.checked=state.selected.has(j.id);check.disabled=j.state!=="succeeded"||!["benchmark","parity"].includes(j.request.kind);check.setAttribute("aria-label","Select "+j.id+" for comparison");
    check.addEventListener("change",()=>{if(check.checked){if(state.selected.size>=10){check.checked=false;message("Select at most ten runs",true);return;}state.selected.add(j.id);}else state.selected.delete(j.id);updateCompare();});
    const action=el("div");action.append(button("View",()=>viewJob(j.id)));
    if(j.state==="queued")action.append(button("Cancel",async()=>{if(!window.confirm("Cancel this queued research experiment?"))return;await api("jobs/"+j.id+"/cancel",{});await refreshJobs();}));
    const stamp=typeof j.created_at==="number"?new Date(j.created_at*1000).toLocaleString():"—";
    const status=el("span",j.state,"state "+j.state);
    for(const v of [check,jobLabel(j),j.request.dataset,stamp,status,action]){const c=el("td");c.append(v instanceof Node?v:el("span",v));row.append(c);}p.append(row);
  }
  if(!state.jobs.length){const r=el("tr"),c=el("td","No experiments on this page");c.colSpan=6;r.append(c);p.append(r);}
  $("page").textContent="Page "+(1+state.offset/state.limit);$("prev").disabled=state.offset===0;$("next").disabled=state.jobs.length<state.limit;
  updateCompare();
}
function updateCompare(){$("compare").disabled=state.selected.size<2;$("compare").textContent="Compare selected ("+state.selected.size+")";}
async function refreshJobs(){
  if(state.refreshing)return;state.refreshing=true;
  try{const data=await api("jobs?limit="+state.limit+"&offset="+state.offset);renderJobs(data);$("connection").textContent="Connected";if(state.current&&["queued","running"].includes(state.current.state)){const j=await api("jobs/"+state.current.id);if(state.current?.id===j.id){if(j.state!==state.current.state)await viewJob(j.id);}}}
  finally{state.refreshing=false;}
}
async function refresh(){
  try{const [s,d]=await Promise.all([api("strategies"),api("datasets")]);renderStrategies(s);renderDatasets(d);await refreshJobs();message("Research data refreshed.");}
  catch(e){$("connection").textContent="Unavailable";message(e.message,true);}
}
function metricsTable(p,metrics){
  table(p,["Strategy","CAGR","Max drawdown","Sharpe","Final NAV","Turnover / yr"],Object.entries(metrics||{}).map(([k,v])=>{v=v.baseline||v;return [k,pct(v.cagr_pct),pct(v.max_drawdown_pct),fmt(v.sharpe),money(v.final_nav),typeof v.annual_turnover==="number"?pct(v.annual_turnover*100):"—"];}));
}
function metricRows(items,field){return (items||[]).map(r=>[Array.isArray(r[field])?r[field].join(" / "):String(r[field]??"—"),pct(r.metrics?.cagr_pct),pct(r.metrics?.max_drawdown_pct),fmt(r.metrics?.sharpe)]);}
function svgNode(tag,attrs={},text){const n=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n;}
function chart(parent,points,key,title,format){
  heading(parent,title);
  const values=points.map(p=>p[key]),lo=Math.min(...values),hi=Math.max(...values),range=hi-lo||1,w=720,h=220,l=90,r=18,top=18,bottom=35;
  const svg=svgNode("svg",{viewBox:"0 0 "+w+" "+h,role:"img","aria-label":title+" from "+points[0].date+" to "+points.at(-1).date,class:"chart"});
  const x=i=>l+(w-l-r)*i/Math.max(1,points.length-1),y=v=>top+(h-top-bottom)*(1-(v-lo)/range);
  for(let i=0;i<5;i++){const value=lo+(hi-lo)*i/4,pos=y(value);svg.append(svgNode("line",{x1:l,y1:pos,x2:w-r,y2:pos}),svgNode("text",{x:l-8,y:pos+4,"text-anchor":"end"},format(value)));}
  svg.append(svgNode("polyline",{points:values.map((v,i)=>x(i).toFixed(2)+","+y(v).toFixed(2)).join(" ")}));
  svg.append(svgNode("text",{x:l,y:h-10},points[0].date),svgNode("text",{x:w-r,y:h-10,"text-anchor":"end"},points.at(-1).date));parent.append(svg);
  parent.append(el("p","Start "+format(values[0])+" · End "+format(values.at(-1))+" · Range "+format(lo)+" to "+format(hi),"muted"));
}
async function loadCurve(j,strategy){
  const p=clear("curve-content");show("curve-content",true);p.append(el("p","Loading curve…"));
  try{const result=await api("jobs/"+j.id+"/curve?strategy="+encodeURIComponent(strategy));if(state.current?.id!==j.id)return;p.replaceChildren();heading(p,strategy+" · "+result.evidence);chart(p,result.points,"nav","Daily portfolio NAV (USD)",money);chart(p,result.points,"drawdown_pct","Drawdown from prior peak",pct);}
  catch(e){if(state.current?.id===j.id)p.replaceChildren(el("p","Curve unavailable: "+e.message,"error"));}
}
async function loadRobustness(j,strategy){
  const p=clear("robust-content");show("robust-content",true);p.append(el("p","Loading robustness…"));
  try{
    const r=await api("jobs/"+j.id+"/robustness?strategy="+encodeURIComponent(strategy));if(state.current?.id!==j.id)return;
    const s=r.scenarios;p.replaceChildren();heading(p,strategy+" · Exploratory robustness");
    const specs=[["Costs (fraction per side)","costs","fee"],["Position count","sizes","positions"],["Rebalance frequency (months)","frequencies","months"],["Calendar phases","calendar_phases","months"],["Top contributor removal (ex-post)","exclusion","n"]];
    for(const [title,key,field] of specs)if(s[key]?.length){heading(p,title);table(p,["Scenario","CAGR","Drawdown","Sharpe"],metricRows(s[key],field));}
    if(s.random_control){heading(p,"Random control distribution");const q=s.random_control.cagr_distribution||{};table(p,["Trials","2.5%","Median","97.5%","Candidate percentile"],[[q.n??"—",pct(q.p025),pct(q.median),pct(q.p975),pct(s.random_control.candidate_percentile*100)]]);p.append(el("p",s.random_control.note||"Descriptive percentile, not a significance test.","muted"));}
    if(s.bootstrap){heading(p,"Paired block bootstrap");table(p,["Benchmark","Block","2.5%","Median","97.5%"],Object.entries(s.bootstrap).flatMap(([k,arr])=>arr.map(x=>[k,x.block_sessions,pct(x.interval.p025),pct(x.interval.median),pct(x.interval.p975)])));p.append(el("p","Historical path resampling; not a forecast or investment probability.","muted"));}
    if(s.subperiods){heading(p,"Subperiods");table(p,["Period","Strategy","CAGR","Drawdown"],s.subperiods.flatMap(x=>x.metrics?Object.entries(x.metrics).map(([k,v])=>[x.period,k,pct(v.cagr_pct),pct(v.max_drawdown_pct)]):[[x.period,x.status,"—","—"]]));}
    if(s.sweep_limitation)p.append(el("p",s.sweep_limitation,"muted"));
  }catch(e){if(state.current?.id===j.id)p.replaceChildren(el("p","Robustness unavailable: "+e.message,"error"));}
}
async function viewJob(id){
  const version=++state.resultVersion;
  const j=await api("jobs/"+id);if(version!==state.resultVersion)return;state.current=j;
  $("result-id").textContent=j.id;const p=clear("result-content");p.append(el("h3",jobLabel(j)),el("p",j.state+(j.error?" · "+j.error:""),"muted"));
  for(const id of ["curve-content","robust-content","signal-form","signal-content"])show(id,false);
  table(p,["Parameter","Value"],Object.entries(j.request));
  heading(p,"Dataset fingerprints");table(p,["Artifact","SHA-256"],Object.entries(j.dataset_fingerprint));
  if(j.state!=="succeeded")return;
  const r=await api("jobs/"+id+"/result");if(version!==state.resultVersion)return;
  p.append(el("p","Evidence: "+r.evidence,"tag"));for(const w of r.warnings||[])p.append(el("p",w,"muted"));
  if(r.metrics){metricsTable(p,r.metrics);if(["parity","benchmark","robustness"].includes(j.request.kind)){
    const choose=el("select");choose.setAttribute("aria-label","Strategy for detail");choices(choose,Object.keys(r.metrics).map(k=>[k,k]));
    const bar=el("div",null,"form-actions");bar.append(choose,button(j.request.kind==="robustness"?"Inspect scenarios":"Plot NAV & drawdown",()=>j.request.kind==="robustness"?loadRobustness(j,choose.value):loadCurve(j,choose.value)));p.append(bar);
  }}
  if(r.inference){heading(p,"Holm-adjusted inference");table(p,["Candidate","Annual relative return","Raw p","Holm p"],Object.entries(r.inference).map(([k,v])=>[k,pct(v.observed_annualized_geometric_relative_pct),fmt(v.p_raw,4),fmt(v.p_holm,4)]));p.append(el("p","Conditional on frozen paths; no prospective alpha claim.","muted"));}
  if(r.folds){heading(p,"Holdout folds");table(p,["Test start","Test end","Candidate/control","CAGR","Drawdown"],r.folds.flatMap(f=>Object.entries(f.test||{}).map(([k,v])=>[f.fold.test_start,f.fold.test_end,k,pct(v.cagr_pct),pct(v.max_drawdown_pct)])));}
  if(j.request.kind==="parity")show("signal-form",true);
}
$("kind").addEventListener("change",builder);
$("refresh").addEventListener("click",refresh);
$("prev").addEventListener("click",async()=>{state.offset=Math.max(0,state.offset-state.limit);try{await refreshJobs();}catch(e){message(e.message,true);}});
$("next").addEventListener("click",async()=>{state.offset+=state.limit;try{await refreshJobs();}catch(e){message(e.message,true);}});
$("theme").addEventListener("click",()=>{const current=document.documentElement.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");document.documentElement.dataset.theme=current==="dark"?"light":"dark";});
$("experiment").addEventListener("submit",async e=>{
  e.preventDefault();if(state.submitting||!$("dataset").value)return;
  const k=$("kind").value,b={kind:k,dataset:$("dataset").value};
  if(k==="parity"||k==="benchmark"){b.start=$("start").value;b.end=$("end").value;}
  if(k==="parity"){b.strategy=$("strategy").value;b.fee=Number($("fee").value)/100;}
  if(k==="robustness"){b.strategy=$("strategy").value;b.random_trials=Number($("random").value);b.bootstrap_trials=Number($("bootstrap").value);b.seed=Number($("seed").value);}
  const fingerprint=JSON.stringify(b);if(state.retry?.fingerprint!==fingerprint)state.retry={fingerprint,key:crypto.randomUUID()};
  state.submitting=true;builder();
  try{const j=await api("jobs",b,state.retry.key);state.retry=null;message("Queued experiment "+j.id);state.offset=0;await refreshJobs();await viewJob(j.id);}
  catch(err){message("Submission: "+err.message+" (retry uses the same key if parameters are unchanged)",true);}
  finally{state.submitting=false;builder();}
});
$("signal-form").addEventListener("submit",async e=>{
  e.preventDefault();if(!state.current)return;const job=state.current.id;
  try{const data=await api("jobs/"+job+"/signals?date="+encodeURIComponent($("signal-date").value));if(state.current?.id!==job)return;const p=clear("signal-content");show("signal-content",true);heading(p,"Signal as of "+data.signal_date);p.append(el("p",data.note,"muted"));const ranks=data.ranks||{},factors=Object.keys(ranks),symbols=[...new Set(factors.flatMap(k=>Object.keys(ranks[k])))].sort();table(p,["Symbol",...factors],symbols.map(t=>[t,...factors.map(k=>fmt(ranks[k][t],3))]));}
  catch(err){message(err.message,true);}
});
$("compare").addEventListener("click",async()=>{
  try{const r=await api("compare",{job_ids:[...state.selected]});const p=clear("compare-content");p.append(el("p",r.note,"muted"));for(const row of r.runs){heading(p,row.id+" · "+row.result.evidence);metricsTable(p,row.result.metrics);}}
  catch(err){message(err.message,true);}
});
refresh();setInterval(()=>{if(!document.hidden)refreshJobs().catch(e=>{message(e.message,true);$("connection").textContent="Unavailable";});},8000);
