import React,{useState} from 'react';

const probes=[
 {question:'When must employees submit expense receipts?',expected:'expense-01'},
 {question:'How many days of annual leave do employees receive?',expected:'leave-01'},
 {question:'Where should I report suspicious email?',expected:'security-01'},
];
export function RetrievalBenchmark({api,headers,after}){
 const [runs,R]=useState([]),[busy,B]=useState(false),[err,E]=useState('');
 async function run(){B(true);E('');let rows=[];R(rows);try{
  for(const mode of ['keyword','corrective','graph']){
   for(const p of probes){
    const x=await api('rag/ask',{method:'POST',headers:headers(),body:{question:p.question,mode}});
    rows=[...rows,{mode,question:p.question,expected:p.expected,hit:x.sources.some(s=>s.id===p.expected),latency:x.latency_ms,trace:x.trace_id}];R(rows);
   }
  }
  await after();
 }catch(e){E(e.message)}finally{B(false)}}
 return <section className="card"><div className="card-head"><h2>Retrieval benchmark</h2><button disabled={busy} onClick={run}>{busy?'Running benchmark…':'Run evidence benchmark'}</button></div><p className="muted">Runs three fixed policy questions against keyword, corrective and graph retrieval. Measures retrieval hit rate, not generated-answer correctness.</p>{err&&<div role="alert" className="notice error">{err}</div>}{runs.length>0&&<><div className="benchmark-grid">{['keyword','corrective','graph'].map(m=>{let r=runs.filter(x=>x.mode===m);let hits=r.filter(x=>x.hit).length;return <div className="metric" key={m}><span>{m} · {r.length}/3 queries</span><strong>{r.length?Math.round(hits/r.length*100)+'%':'—'}</strong><progress aria-label={m+' retrieval hit rate'} value={hits} max={r.length||1}/><small>{r.length?Math.round(r.reduce((s,x)=>s+x.latency,0)/r.length)+' ms average':'Not run yet'}</small></div>})}</div><div className="table-scroll"><table><thead><tr><th>Mode</th><th>Question</th><th>Expected evidence</th><th>Hit</th><th>Latency</th></tr></thead><tbody>{runs.map((r,i)=><tr key={i}><td>{r.mode}</td><td>{r.question}</td><td>{r.expected}</td><td>{r.hit?'Yes':'No'}</td><td>{r.latency} ms</td></tr>)}</tbody></table></div></>}</section>
}
function signature(r){return JSON.stringify(r.results.map(x=>[x.input,x.expected]))}
export function ExperimentCompare({runs}){
 const [a,A]=useState(''),[b,B]=useState('');
 if(runs.length<2)return null;
 const first=runs.find(r=>r.id===a)||runs[1],second=runs.find(r=>r.id===b)||runs[0],same=signature(first)===signature(second);
 const label=r=>r.mode+' · '+(r.variant||'structured')+' · '+(r.source?.repo||'benchmark')+' · '+new Date(r.timestamp).toLocaleString();
 return <section className="card"><div className="card-head"><h2>Compare experiments</h2></div><div className="fields"><label>Baseline run<select value={first.id} onChange={e=>A(e.target.value)}>{runs.map(r=><option key={r.id} value={r.id}>{label(r)}</option>)}</select></label><label>Candidate run<select value={second.id} onChange={e=>B(e.target.value)}>{runs.map(r=><option key={r.id} value={r.id}>{label(r)}</option>)}</select></label></div>{!same?<div className="notice error">The source evidence or benchmark cases differ. Select runs with identical inputs before comparing scores.</div>:<><p className="muted">Matched {first.results.length} cases with identical evidence. Delta is candidate minus baseline, in percentage points.</p><div className="table-scroll"><table><thead><tr><th>Quality measure</th><th>Baseline</th><th>Candidate</th><th>Change</th></tr></thead><tbody>{Object.keys(first.averages).map(k=>{let delta=Math.round((second.averages[k]-first.averages[k])*100);return <tr key={k}><td>{k}</td><td>{Math.round(first.averages[k]*100)}%</td><td>{Math.round(second.averages[k]*100)}%</td><td className={delta>0?'positive':delta<0?'negative':''}>{delta>0?'+':''}{delta} pp</td></tr>})}<tr><td>Mean latency</td><td>{mean(first)} ms</td><td>{mean(second)} ms</td><td>{mean(second)-mean(first)} ms</td></tr></tbody></table></div><details><summary>Inspect paired outputs</summary>{first.results.map((r,i)=><div key={r.case_id}><h3>Case {r.case_id}</h3><div className="paired"><pre>{r.output}</pre><pre>{second.results[i].output}</pre></div></div>)}</details></>}</section>
}
const mean=r=>Math.round(r.results.reduce((s,x)=>s+x.latency_ms,0)/r.results.length);
const CITY={lisbon:[38.7223,-9.1393],amsterdam:[52.3676,4.9041],berlin:[52.52,13.405]};
export function LiveTripWeather({destination}){
 const [data,D]=useState(null),[busy,B]=useState(false),[error,E]=useState('');
 const coords=CITY[String(destination||'').toLowerCase()];if(!coords)return null;
 async function fetchForecast(){B(true);E('');D(null);try{
  const qs=new URLSearchParams({latitude:String(coords[0]),longitude:String(coords[1]),daily:'temperature_2m_min,temperature_2m_max,precipitation_probability_max',timezone:'auto',forecast_days:'7'});
  const response=await fetch('https://api.open-meteo.com/v1/forecast?'+qs,{signal:AbortSignal.timeout(15000)});
  if(!response.ok)throw new Error('Forecast provider returned '+response.status);
  const r=await response.json();if(!r.daily?.time?.length||!Array.isArray(r.daily.temperature_2m_max)||!Array.isArray(r.daily.temperature_2m_min)||!Array.isArray(r.daily.precipitation_probability_max))throw new Error('Unexpected forecast response');
  D({destination,timezone:r.timezone,received:new Date().toISOString(),daily:r.daily});
 }catch(e){E('Live forecast unavailable: '+e.message)}finally{B(false)}}
 return <section className="weather-tool"><div className="card-head"><h3>Live destination weather</h3><button className="secondary" disabled={busy} onClick={fetchForecast}>{busy?'Fetching…':'Get 7-day forecast'}</button></div><p className="muted">Optional real weather lookup for the next seven calendar days, not necessarily your travel dates. Source: <a href="https://open-meteo.com/">Open-Meteo</a>.</p>{error&&<p role="alert" className="notice error">{error}</p>}{data?.destination===destination&&<><small className="muted">Retrieved {new Date(data.received).toLocaleString()} · {data.timezone}</small><div className="table-scroll"><table><thead><tr><th>Date</th><th>Low / high</th><th>Precipitation probability</th></tr></thead><tbody>{data.daily.time.map((day,i)=><tr key={day}><td>{day}</td><td>{data.daily.temperature_2m_min[i]??'—'} / {data.daily.temperature_2m_max[i]??'—'} °C</td><td>{data.daily.precipitation_probability_max[i]??'—'}%</td></tr>)}</tbody></table></div></>}</section>
}
