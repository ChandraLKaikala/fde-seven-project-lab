import React,{useState} from 'react';

const STORAGE='fde-delivery-case-v5';
const STEPS=[
 {title:'Define requirement',module:'Discovery',detail:'Create a testable finance requirement in the discovery backlog.'},
 {title:'Extract invoice',module:'Document review',detail:'Extract synthetic invoice fields, calculate taxes and suggest the GL account.'},
 {title:'Human approval',module:'Document review',detail:'Inspect the extracted amounts and approve the document explicitly.'},
 {title:'Publish integration event',module:'Integration',detail:'Register a fictional account, authenticate and publish the approved record.'},
 {title:'Retrieve financial policy',module:'Knowledge',detail:'Retrieve the authorized GL policy and record its evidence and trace.'},
 {title:'Reconcile using an agent',module:'Agents',detail:'Use the calculator tool to check the exact invoice total in cents.'},
 {title:'Run quality gate',module:'Evaluations',detail:'Run a reference benchmark and a deliberately bad regression; verify the gate catches it.'},
 {title:'Ship verified task',module:'Deployment',detail:'Persist a task, mark it complete, and verify the record from storage.'},
];
const initial=()=>({id:null,createdAt:null,records:[],vendor:'Tulip Office Supplies',net:10000,tax:2100,total:12100});
function read(){try{let c=JSON.parse(sessionStorage.getItem(STORAGE)||'null');return c&&Array.isArray(c.records)&&c.records.length<=STEPS.length?c:initial()}catch{return initial()}}
const money=c=>new Intl.NumberFormat('en-IE',{style:'currency',currency:'EUR'}).format(c/100);
function persist(c){try{sessionStorage.setItem(STORAGE,JSON.stringify(c))}catch{}}
function download(c){const u=URL.createObjectURL(new Blob([JSON.stringify(c,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=c.id+'-evidence.json';a.click();URL.revokeObjectURL(u)}
function insist(ok,message){if(!ok)throw new Error(message)}
export async function runDeliveryStep(api,c,keys){
 const n=c.records.length,stamp=c.id,review=c.records[1]?.evidence,auth={Authorization:'Bearer '+keys.finance},agent={'X-Workspace-Key':keys.agent};
 if(n===0){
  const r=await api('discovery/requirements',{method:'POST',body:{title:stamp+' · Verify office-supply invoice',stakeholder:'Finance lead',acceptance:'Correct invoice arithmetic, finance review, GL evidence and completed delivery task',priority:'must',status:'accepted'}});
  insist(r.id,'Requirement not persisted');return {summary:'Requirement '+r.id+' accepted',evidence:r}
 }
 if(n===1){
  const text=['INVOICE','Vendor: '+c.vendor,'Invoice number: '+stamp,'Date: '+new Date().toISOString().slice(0,10),'Currency: EUR','Net: '+(c.net/100).toFixed(2),'VAT: '+(c.tax/100).toFixed(2),'Total: '+(c.total/100).toFixed(2),'Description: Office stationery'].join('\n');
  const r=await api('review/reviews',{method:'POST',body:{text}});
  insist(r.id,'Invoice not persisted');return{summary:r.errors.length?'Invoice requires review':'Invoice extracted · GL '+r.gl_account,evidence:r}
 }
 if(n===2){
  insist(review&&review.errors.length===0,'Resolve invoice exceptions in Document Review before approval.');
  const r=await api('review/reviews/'+review.id+'/decision',{method:'POST',body:{action:'approved',revision:review.revision??0,reason:'Human confirmed synthetic case '+stamp}});
  insist(r.status==='approved','Approval not confirmed');
  const history=await api('review/reviews/'+review.id+'/history');insist(history.some(x=>x.action==='approved'),'Approval audit missing');
  return{summary:'Approved · '+history.length+' audit event(s)',evidence:{review_id:review.id,status:r.status,history}}
 }
 if(n===3){
  const email='fde-'+crypto.randomUUID()+'@example.test',password=crypto.randomUUID()+'Aa1!';
  const account=await api('integration/users',{method:'POST',body:{email,password}});
  const login=await api('integration/login',{method:'POST',body:new URLSearchParams({username:email,password})});
  const headers={Authorization:'Bearer '+login.access_token};
  const p=await api('integration/posts',{method:'POST',headers,body:{title:stamp+' approved invoice',content:review.vendor+' · '+review.currency+' '+review.total+' · GL '+review.gl_account}});
  const records=await api('integration/posts?search='+encodeURIComponent(stamp),{headers});insist(records.some(x=>x.id===p.id),'Published record could not be read');
  return{summary:'Authenticated event '+p.id+' persisted',evidence:{account_id:account.id,post:p}}
 }
 if(n===4){
  const r=await api('rag/ask',{method:'POST',headers:auth,body:{question:'What GL account do office supplies use?',mode:'keyword'}});
  insist(r.sources?.some(x=>x.id==='finance-02')&&r.answer.includes(String(review.gl_account)),'GL policy not confirmed by retrieved evidence');
  return{summary:'GL '+review.gl_account+' supported by finance-02',evidence:r}
 }
 if(n===5){
  const r=await api('agents/chat',{method:'POST',headers:agent,body:{message:'calculate '+c.net+' + '+c.tax}});
  insist(r.active_tool==='calculator'&&r.messages.at(-1)?.content.includes(String(c.total)),'Calculator result differs from expected cents');
  return{summary:'Agent confirmed '+money(c.total),evidence:r}
 }
 if(n===6){
  const good=await api('eval/run',{method:'POST',body:{mode:'reference',variant:'structured'}});
  const bad=await api('eval/run',{method:'POST',body:{mode:'regression',variant:'structured'}});
  insist(good.passed&&!bad.passed,'Quality gate did not pass reference and reject the intentional regression');
  return{summary:'Reference passed; injected regression rejected',evidence:{reference:{id:good.id,averages:good.averages,passed:good.passed},regression:{id:bad.id,averages:bad.averages,passed:bad.passed}}}
 }
 if(n===7){
  const task=await api('deployment/api/tasks',{method:'POST',body:{title:stamp+' · Verified finance delivery'}});
  const done=await api('deployment/api/tasks/'+task.id,{method:'PATCH'});
  insist(done.done&&(await api('deployment/api/tasks')).some(t=>t.id===task.id&&t.done),'Task was not saved as completed');
  const r=c.records[0].evidence;
  const verified=await api('discovery/requirements/'+r.id,{method:'PUT',body:{...r,status:'verified'}});
  insist(verified.status==='verified','Requirement not verified');
  return{summary:'Delivery task completed; original requirement verified',evidence:{task:done,requirement:verified}}
 }
 throw new Error('Case complete')
}
export default function DeliveryCase({api,publicMode,onProgress}){
 const [c,C]=useState(read),[busy,B]=useState(false),[error,E]=useState(''),[finance,F]=useState('local-finance-demo'),[agent,A]=useState('local-agent-demo'),[selected,S]=useState(null);
 const n=c.records.length,complete=n===STEPS.length;
 function update(v){C(v);persist(v)}
 function start(){E('');S(null);update({...initial(),id:'FDE-'+crypto.randomUUID().slice(0,8).toUpperCase(),createdAt:new Date().toISOString()})}
 async function next(){B(true);E('');const started=performance.now();try{const result=await runDeliveryStep(api,c,{finance,agent});const item={step:n+1,module:STEPS[n].module,timestamp:new Date().toISOString(),latency_ms:Math.round(performance.now()-started),...result};const updated={...c,records:[...c.records,item]};update(updated);S(n);onProgress?.()}catch(e){E(e.message+'. A request may have saved a record before failing; inspect the relevant module before retrying.')}finally{B(false)}}
 const review=c.records[1]?.evidence,active=c.records[selected??n-1];
 return <section className="delivery-panel" id="delivery-case">
 <div className="delivery-header"><div><div className="case-caption">Guided delivery</div><h2>From business requirement to release</h2><p>Run a connected synthetic invoice scenario. Every successful stage creates or reads actual records through the selected runtime.</p></div><div className="case-runtime">{publicMode?'Browser storage':'Live service gateway'}</div></div>
 {!c.id?<div className="case-start"><div className="case-preview"><div className="case-doc-icon" aria-hidden="true">▤</div><div><strong>{c.vendor}</strong><small>Sample invoice · EUR · net €100.00 + VAT €21.00</small></div><b>{money(c.total)}</b></div><button onClick={start}>Start delivery case</button></div>:<>
 <div className="case-info"><span><b>{c.id}</b><small> · {c.vendor} · {money(c.total)}</small></span><span className="case-steps-count">{n}/{STEPS.length} passed</span></div><progress aria-label="Delivery case progress" value={n} max={STEPS.length}/>
 <div className="case-body"><ol className="case-timeline">{STEPS.map((s,i)=><li key={s.title} className={i<n?'done':i===n?'current':''}><button className="case-stage" disabled={i>=n} onClick={()=>S(i)}><span className="case-number">{i<n?'✓':i+1}</span><span><strong>{s.title}</strong><small>{s.module}</small></span><span className="case-stage-state">{i<n?'Passed':i===n?'Ready':'Waiting'}</span></button></li>)}</ol>
 <div className="case-inspector"><h3>{complete?'Release evidence':STEPS[n].title}</h3>{!complete&&<p>{STEPS[n].detail}</p>}
 {n===2&&review&&<div className="case-review"><strong>{review.vendor}</strong><dl><dt>Invoice</dt><dd>{review.document_number}</dd><dt>Net</dt><dd>{review.net} EUR</dd><dt>VAT</dt><dd>{review.vat} EUR</dd><dt>Total</dt><dd>{review.total} EUR</dd><dt>GL</dt><dd>{review.gl_account||'Unassigned'}</dd></dl>{review.errors.length>0&&<div role="alert" className="notice error">{review.errors.join('; ')}</div>}</div>}
 {n===4&&!publicMode&&<label>Finance access key<input type="password" value={finance} onChange={e=>F(e.target.value)}/></label>}{n===5&&!publicMode&&<label>Agent workspace key<input type="password" value={agent} onChange={e=>A(e.target.value)}/></label>}
 {error&&<div role="alert" className="notice error">{error}</div>}
 {!complete?<button disabled={busy||(n===2&&review?.errors?.length>0)} onClick={next}>{busy?'Running step…':n===2?'Approve synthetic invoice':'Run next stage'}</button>:<div className="notice good">All eight checkpoints passed in this scenario. The original requirement is verified and the delivery task is stored.</div>}
 {active&&<details open={selected!==null}><summary>Inspect {STEPS[active.step-1].title.toLowerCase()} evidence</summary><p>{active.summary} · {active.latency_ms} ms</p><pre>{JSON.stringify(active.evidence,null,2)}</pre></details>}
 <div className="case-actions"><button className="secondary" disabled={busy||!n} onClick={()=>download(c)}>Export case evidence</button><button className="secondary" disabled={busy} onClick={()=>{if(confirm('Start a new case? Existing module records will be retained.'))start()}}>New case</button></div></div></div></>}
 </section>
}
