"""Self-contained local HTML report, no external scripts or network calls."""
import json


def render(report):
    payload=json.dumps(report,ensure_ascii=False,allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return TEMPLATE.replace("__PAYLOAD__",payload)


TEMPLATE=r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stock Research · Quant Research</title>
<style>
:root{color-scheme:light dark;--bg:#f4f6fa;--panel:#fff;--ink:#172538;--muted:#627185;--line:#dce3ed;--accent:#2563eb}
@media(prefers-color-scheme:dark){:root{--bg:#111827;--panel:#1b2637;--ink:#e7edf5;--muted:#a8b5c8;--line:#354258;--accent:#93b4ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,sans-serif}
main{max-width:1280px;margin:auto;padding:24px}h1{font-size:clamp(26px,4vw,40px);margin:0}h2{font-size:19px;margin:0 0 12px}
p{margin:8px 0}.muted,small{color:var(--muted)}.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;margin:16px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:16px}.grid .panel{margin:0}
.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:right;border-bottom:1px solid var(--line);padding:9px 12px;white-space:nowrap}th:first-child,td:first-child{text-align:left}
button,select{font:inherit;background:var(--panel);color:var(--ink);border:1px solid var(--line);padding:7px 12px;border-radius:8px;cursor:pointer}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--accent)}
details.strategy-description{margin:0 0 12px;padding:8px 12px;border-left:2px solid var(--line);font-size:13px;color:var(--muted)}details.strategy-description summary{cursor:pointer;color:var(--ink)}details.strategy-description p{margin:6px 0}textarea#strategy-config{display:block;width:100%;margin:8px 0;font:12px/1.5 monospace;padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--ink)}label.strategy-weight{display:grid;grid-template-columns:minmax(150px,1fr) 100px 65px;gap:8px;align-items:center;margin:8px 0}label.strategy-weight input{width:100%;font:inherit;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:5px}label.weight{display:grid;grid-template-columns:140px 1fr 54px;gap:8px;margin:10px 0}input[type=range]{width:100%;accent-color:var(--accent)}
svg{width:100%;height:auto;max-height:430px;overflow:visible}.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:13px}.legend label{display:flex;gap:6px;align-items:center}
.notice{border-left:3px solid #d97706;padding-left:12px}.score{font-size:22px;font-weight:650}footer{margin-top:24px;font-size:13px}
@media(max-width:600px){main{padding:12px}.panel{padding:14px}label.weight{grid-template-columns:110px 1fr 45px}}
</style></head><body><main>
<header><p class="muted">QUANT RESEARCH / STOCK RESEARCH</p><h1>Company comparison</h1><p id="meta" class="muted"></p><p id="notice" class="notice"></p></header>
<section class="panel"><h2>Selected companies</h2><div id="overview" class="scroll"></div><p id="missing" class="muted"></p></section>
<section class="panel"><h2>Strategy summary · weighted comparison</h2><p id="strategy-notice" class="muted"></p><div id="strategy-presets"></div><p id="preset-note" class="muted"></p><label for="strategy-config" class="muted">Custom weight configuration (JSON; copy to reuse with CLI/API)</label><textarea id="strategy-config" rows="3" readonly></textarea><div id="strategy-weights"></div><div id="strategy-total" class="scroll"></div><h3>Contribution by strategy (points /100)</h3><div id="strategy-contributions" class="scroll"></div><p class="muted">Set any weight to zero to exclude it. Missing positive-weight scores prevent a final score; no imputation or hidden redistribution. Compare only the companies you chose.</p></section>
<section class="panel"><h2>Strategy matrix · S01–S11</h2><h3>Comparable rank scores (0–100)</h3><div id="strategy-normalized" class="scroll"></div><h3>Original signals and ranks</h3><div id="methods" class="scroll"></div><p class="muted">Native scores and ranks in the original universe. Native S05 score is not a percentile; S04/S11 are component signals only. The comparable view uses rank percentiles and explicit component proxies. Historical verdicts are not forecasts.</p></section>
<section class="panel"><h2>Historical evidence · research potential</h2><p id="audit-note" class="muted"></p><div id="audit-ranking" class="scroll"></div></section>
<div class="grid"><section class="panel"><h2>Factor radar</h2><div id="legend" class="legend"></div><svg id="radar" viewBox="0 0 460 365" role="img" aria-label="Factor radar"></svg></section>
<section class="panel"><h2>Weight explorer</h2><div id="presets"></div><div id="weights"></div><div id="weighted" class="scroll"></div><h3>Frozen five-factor profiles</h3><div id="rwc-profiles" class="scroll"></div><p class="muted">RWC01/02 used the equal profile; RWC03/04 used balanced, with RWC04 adding a stability condition. These are descriptive values only, not current eligibility or selections.</p><p class="muted">Weights normalize automatically. Missing axes stay unavailable, even at zero weight. No recommendation.</p></section></div>
<section class="panel"><h2>Historical evolution</h2><label>Metric <select id="metric"></select></label><div id="histlegend" class="legend"></div><svg id="history" viewBox="0 0 800 320" role="img" aria-label="Historical factor chart"></svg><p class="muted">Gaps are not interpolated. The final observation can be an intra-month snapshot.</p></section>
<section class="panel"><h2>Underlying factors and changes</h2><div id="raw" class="scroll"></div><p class="muted">Ratios shown as percentages; changes in percentage points since the preceding available snapshot. These are legacy proxies, not financial statements.</p></section>
<section class="panel"><h2>Price performance and risk</h2><div id="risk" class="scroll"></div></section>
<footer id="limitations" class="muted"></footer>
</main><script id="payload" type="application/json">__PAYLOAD__</script>
<script>
"use strict";
const d=JSON.parse(document.getElementById("payload").textContent), C=d.companies, A=d.axes;
const colors=["#2563eb","#0d9488","#d97706","#a855f7","#dc2626","#0891b2","#64748b","#be185d","#65a30d","#7c3aed"];
const $=id=>document.getElementById(id), num=x=>typeof x==="number"&&Number.isFinite(x), pct=x=>num(x)?(x*100).toFixed(2)+"%":"—", pts=x=>num(x)?(x*100).toFixed(2):"—", fmt=x=>num(x)?x.toFixed(2):"—";
function el(tag,txt){let e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;return e}
function table(id,headers,rows){const t=el("table"),head=el("thead"),tr=el("tr");headers.forEach(x=>tr.append(el("th",x)));head.append(tr);t.append(head);const body=el("tbody");rows.forEach(row=>{let r=el("tr");row.forEach(x=>r.append(el("td",x)));body.append(r)});t.append(body);$(id).replaceChildren(t)}
const names=C.map(c=>c.ticker);
$("meta").textContent=d.as_of+" · "+d.dataset+" · "+d.coverage.complete+"/"+d.coverage.active+" complete scores · historical snapshot";
$("notice").textContent=d.notice;
$("missing").textContent=Object.entries(d.unavailable).map(([k,v])=>k+": "+v).join(" · ");
table("overview",["Metric",...names],[["Company",...C.map(c=>c.company)],["Sector",...C.map(c=>c.sector)],["Close (USD)",...C.map(c=>fmt(c.price_close_usd))],["Coverage",...C.map(c=>c.status)],["Balanced score /100",...C.map(c=>pts(c.balanced))],["Score change (points)",...C.map(c=>{const h=c.history;return h.length>1&&num(h[h.length-2].row?.balanced)&&num(c.balanced)?pts(c.balanced-h[h.length-2].row.balanced):"—"})],["Weight stability ≥85",...C.map(c=>pct(c.stability85))]]);
const methods=d.strategy_summary.ids;
table("methods",["Method",...names,"Historical verdict"],methods.map(k=>[k+" · "+(d.evidence[k]?.name||d.strategy_summary.labels[k]),...C.map(c=>Object.entries(c.methods?.[k]?.components||{}).map(([m,z])=>m+": "+(z?fmt(z.score*(m==="Consensus"?1:100))+" (#"+z.rank+"/"+z.universe_size+")":"—")).join(" / ")),(d.evidence[k]?.final_verdict||"Unavailable")]));
const sd=d.strategy_summary, sk=sd.ids;
const audit=sd.historical_evidence;
$("audit-note").textContent=audit.status==="available"?audit.notice+" · "+audit.as_of+" · "+audit.universe:audit.reason;
table("audit-ranking",["Order","Strategy","Research potential /100","Robustness /100","Excess vs equal-weight (pp/year)","Max drawdown","Verdict"],
audit.ranking.map((k,i)=>{const a=audit.strategies[k];return [String(i+1),k+" · "+sd.labels[k],fmt(a.research_potential),fmt(a.robustness),fmt(a.excess_ew_pp),fmt(a.max_drawdown_pct)+"%",a.verdict]}));
$("preset-note").textContent="Default: family balanced (unless custom weights supplied). "+sd.preset_notes.fundamental_review;
let sw=Object.fromEntries(sk.map(k=>[k,sd.weights[k]*100]));
$("strategy-notice").textContent=sd.notice+" "+sd.ties;
function strategyValues(c){return c.strategy_summary.scores}
function updateStrategy(){
  const total=sk.reduce((a,k)=>a+sw[k],0), valid=total>0&&Number.isFinite(total)&&sk.every(k=>num(sw[k])&&sw[k]>=0&&sw[k]<=1000000);
  const w=Object.fromEntries(sk.map(k=>[k,valid?sw[k]/total:0]));
  sk.forEach(k=>{$("sw-"+k).textContent=valid?pct(w[k]):"—"});
  $("strategy-config").value=valid?JSON.stringify(sw):"Invalid weights";
  const results=C.map(c=>{
    const v=strategyValues(c),missing=sk.filter(k=>w[k]>0&&!num(v[k]));
    const coverage=sk.reduce((a,k)=>a+(num(v[k])?w[k]:0),0);
    return [c.ticker,valid&&!missing.length?pts(sk.reduce((a,k)=>a+(w[k]>0?w[k]*v[k]:0),0)):"—",valid?pct(coverage):"—",missing.join(", ")||"—"];
  });
  table("strategy-total",["Company","Weighted score /100","Weighted coverage","Missing strategies"],results);
  table("strategy-contributions",["Strategy","Normalized weight",...names],
    [...sk.map(k=>[k,valid?pct(w[k]):"—",...C.map(c=>!valid?"—":w[k]===0?"0.00":num(strategyValues(c)[k])?pts(w[k]*strategyValues(c)[k]):"—")]),
      ["Total","",...results.map(r=>r[1])]]);
  table("strategy-normalized",["Strategy",...names],sk.map(k=>[k,...C.map(c=>pts(strategyValues(c)[k]))]));
}
function strategyControls(){
  $("strategy-weights").replaceChildren();
  sk.forEach(k=>{
    const label=el("label",k+" · "+sd.labels[k]);label.className="strategy-weight";
    const input=el("input");input.type="number";input.min=0;input.max=1000000;input.step="any";input.value=String(Number(sw[k].toFixed(8)));
    input.oninput=()=>{sw[k]=input.value===""?NaN:Number(input.value);$("preset-note").textContent="Custom analytical preference weights; not fitted to returns.";updateStrategy()};
    const out=el("span");out.id="sw-"+k;label.append(input,out);$("strategy-weights").append(label);
    const info=sd.descriptions[k],detail=el("details");detail.className="strategy-description";
    detail.append(el("summary",info.role+" · What this measures"));
    for(const [title,key] of [["Objective","objective"],["Calculation","calculation"],["Limitations","limitation"]]){
      const p=el("p");p.append(el("strong",title+": "),document.createTextNode(info[key]));detail.append(p)
    }
    $("strategy-weights").append(detail)
  });
  updateStrategy()
}
$("strategy-presets").replaceChildren();
Object.entries(sd.presets).forEach(([name,p])=>{const b=el("button",name.replaceAll("_"," "));b.onclick=()=>{sw=Object.fromEntries(sk.map(k=>[k,p[k]*100]));$("preset-note").textContent=sd.preset_notes[name];strategyControls()};$("strategy-presets").append(b," ")});
strategyControls();
table("rwc-profiles",["Profile",...names],[...Object.keys(d.presets).map(k=>[k,...C.map(c=>pts(c[k]))]),["Stability ≥85",...C.map(c=>pct(c.stability85))]]);
let weights=[...d.presets.balanced].map(x=>x*100);
const active=C.map(()=>true);
function svg(tag,attrs,txt){const e=document.createElementNS("http://www.w3.org/2000/svg",tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(txt!==undefined)e.textContent=txt;return e}
function point(i,r){let a=-Math.PI/2+i*2*Math.PI/A.length;return [230+r*Math.cos(a),177+r*Math.sin(a)]}
function radar(){let s=$("radar");s.replaceChildren();for(let j=1;j<=4;j++){s.append(svg("polygon",{points:A.map((_,i)=>point(i,120*j/4).join(",")).join(" "),fill:"none",stroke:"currentColor",opacity:.18}))}
A.forEach((a,i)=>{const [x,y]=point(i,120),[lx,ly]=point(i,143);s.append(svg("line",{x1:230,y1:177,x2:x,y2:y,stroke:"currentColor",opacity:.18}));s.append(svg("text",{x:lx,y:ly,"text-anchor":i===0?"middle":lx<220?"end":"start",fill:"currentColor","font-size":12},a))});
C.forEach((c,i)=>{if(!active[i]||!A.every(a=>num(c.signals[a])))return;s.append(svg("polygon",{points:A.map((a,j)=>point(j,120*c.signals[a]).join(",")).join(" "),stroke:colors[i],"stroke-width":2,fill:colors[i],"fill-opacity":.11}))})}
function legends(){for(const id of ["legend","histlegend"]){$(id).replaceChildren();C.forEach((c,i)=>{const l=el("label"),b=el("input");b.type="checkbox";b.checked=active[i];b.onchange=()=>{active[i]=b.checked;legends();radar();history()};l.style.color=colors[i];l.append(b,document.createTextNode(c.ticker+(c.status==="complete"?"":" (incomplete)")));$(id).append(l)})}}
function updateWeights(){const sum=weights.reduce((a,b)=>a+b,0);A.forEach((_,i)=>{$("w"+i).textContent=sum?(weights[i]/sum*100).toFixed(1)+"%":"—"});table("weighted",["Company","Weighted score /100"],C.map(c=>[c.ticker,sum&&A.every(a=>num(c.signals[a]))?pts(A.reduce((s,a,i)=>s+c.signals[a]*weights[i]/sum,0)):"—"]))}
function controls(){$("weights").replaceChildren();A.forEach((a,i)=>{let l=el("label",a);l.className="weight";let input=el("input");input.type="range";input.min=0;input.max=100;input.step=.1;input.value=weights[i];input.oninput=()=>{weights[i]=Number(input.value);updateWeights()};let val=el("span");val.id="w"+i;l.append(input,val);$("weights").append(l)});updateWeights()}
$("presets").replaceChildren();
Object.entries(d.presets).forEach(([k,v])=>{let b=el("button",k.replace("_"," "));b.onclick=()=>{weights=v.map(x=>x*100);controls()};$("presets").append(b," ")});
const metrics=[["balanced","Balanced score"],...A.map(a=>["signal:"+a,a]),...Object.entries(d.raw_labels).map(([k,v])=>["raw:"+k,v])];
$("metric").replaceChildren();
metrics.forEach(([k,v])=>{let o=el("option",v);o.value=k;$("metric").append(o)});
function history(){let s=$("history");s.replaceChildren();let key=$("metric").value;
function value(r){if(!r)return null;if(key.startsWith("raw:"))return r.raw_factors[key.slice(4)];if(key.startsWith("signal:"))return r.signals[key.slice(7)];return r[key]}
let all=C.filter((_,i)=>active[i]).flatMap(c=>c.history.map(h=>value(h.row))).filter(num);
if(!all.length){s.append(svg("text",{x:400,y:150,"text-anchor":"middle",fill:"currentColor"},"No data"));return}
let lo=key.startsWith("raw:")?Math.min(...all):0,hi=key.startsWith("raw:")?Math.max(...all):1;if(lo===hi){lo-=.01;hi+=.01}
let dates=C[0].history.map(h=>h.date), x=i=>65+710*i/Math.max(1,dates.length-1),y=v=>265-(v-lo)/(hi-lo)*225;
for(let j=0;j<=4;j++){let v=lo+(hi-lo)*j/4;s.append(svg("line",{x1:65,y1:y(v),x2:775,y2:y(v),stroke:"currentColor",opacity:.12}));s.append(svg("text",{x:58,y:y(v)+4,"text-anchor":"end",fill:"currentColor","font-size":11},pts(v)))}
for(let i of [...new Set([0,Math.floor((dates.length-1)/2),dates.length-1])])s.append(svg("text",{x:x(i),y:288,fill:"currentColor","font-size":11,"text-anchor":i===0?"start":i===dates.length-1?"end":"middle"},dates[i]));
C.forEach((c,k)=>{if(!active[k])return;let path="",open=false;c.history.forEach((h,i)=>{let v=value(h.row);if(!num(v)){open=false;return}path+=(open?" L":" M")+x(i)+" "+y(v);open=true;s.append(svg("circle",{cx:x(i),cy:y(v),r:1.6,fill:colors[k]}))});s.append(svg("path",{d:path,stroke:colors[k],fill:"none","stroke-width":2}))})}
$("metric").onchange=history;
table("raw",["Factor",...names],Object.entries(d.raw_labels).map(([k,v])=>[v,...C.map(c=>pct(c.raw_factors[k])+(c.changes[k]?" (Δ "+pts(c.changes[k].delta)+" pp)":""))]));
table("risk",["Metric",...names],["return_21d","return_63d","return_126d","return_252d","volatility_252d","beta_spy_252d","max_drawdown_252d"].map(k=>[k,...C.map(c=>k.startsWith("beta")?fmt(c.risk?.[k]):pct(c.risk?.[k]))]));
$("limitations").textContent=d.limitations.join(" · ");
legends();controls();radar();history();
</script></body></html>"""


def dashboard_assets():
    """Use the same renderer in the authenticated dashboard, with strict CSP."""
    css=TEMPLATE.split("<style>",1)[1].split("</style>",1)[0]
    css+="\n.query{display:flex;gap:12px;flex-wrap:wrap;align-items:end}.query label{display:grid;gap:4px;flex:1;min-width:150px}.query input{font:inherit;padding:9px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--ink)}a{color:var(--accent)}[hidden]{display:none!important}.query button{font-weight:600}"
    html=TEMPLATE.split('<script id="payload"',1)[0]
    html=html.replace("<style>"+TEMPLATE.split("<style>",1)[1].split("</style>",1)[0]+"</style>",
                      '<link rel="stylesheet" href="/stock-research.css"><script defer src="/stock-research.js"></script>')
    html=html.replace('<header>', '<a href="/">← Research workspace</a><header>',1)
    html=html.replace('<section class="panel"><h2>Selected companies', '''<section class="panel">
<h2>Compare companies</h2><form id="stock-query" class="query">
<label>Tickers (comma or space separated)<input id="tickers" value="NVDA,AAPL,AMD,AVGO" required maxlength="410"></label>
<label>History snapshots<input id="months" type="number" min="1" max="168" value="60" required></label>
<button id="run-compare" type="submit">Analyse</button></form>
<p id="query-status" role="status" aria-live="polite" class="muted">Select up to ten companies. Results use the latest local cache.</p>
</section><div id="report-content" hidden><section class="panel"><h2>Selected companies''',1)
    html=html.replace('</main>','</div></main>')+'</body></html>'
    js=TEMPLATE.split("<script>",1)[1].split("</script>",1)[0]
    js=js.replace('const d=JSON.parse(document.getElementById("payload").textContent), C=d.companies, A=d.axes;',
                  'const C=d.companies, A=d.axes;',1)
    js="\"use strict\";\nfunction mount(d){\n"+js+"\n}\n"+'''
const query=document.getElementById("stock-query"), statusNode=document.getElementById("query-status"),
      runButton=document.getElementById("run-compare"), content=document.getElementById("report-content");
query.addEventListener("submit",async e=>{
  e.preventDefault();runButton.disabled=true;content.hidden=true;statusNode.textContent="Analysing local snapshot…";
  try{
    const tickers=document.getElementById("tickers").value.split(/[ ,;]+/).filter(Boolean);
    const history_months=Number(document.getElementById("months").value);
    const response=await fetch("/v1/stock-research/compare",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({tickers,history_months})});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||("HTTP "+response.status));
    mount(result);content.hidden=false;statusNode.textContent="Loaded "+result.companies.length+" companies · "+result.as_of;
  }catch(error){statusNode.textContent="Unable to compare: "+error.message}
  finally{runButton.disabled=false}
});
'''
    return {"/stock-research":(html,"text/html; charset=utf-8"),
            "/stock-research.css":(css,"text/css; charset=utf-8"),
            "/stock-research.js":(js,"text/javascript; charset=utf-8")}
