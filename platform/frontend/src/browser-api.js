import {amountError,nextRevision} from './invoice.js';
/**
 * GitHub Pages execution engine: real local data operations, no server.
 * This is deliberately separate from the Docker API implementations.
 * Browser storage does not provide enterprise security or server isolation.
 */
import policies from '../../../04-enterprise-rag/policies.json';
import {dataset,task,scorers,validRun,validFeedback} from '../../../06-ai-evaluations/changelog.mjs';
import {repositoryEvidence} from '../../../06-ai-evaluations/github-changelog.mjs';

const key='fde-workbench-v1';
function db(){return JSON.parse(localStorage.getItem(key)||'{}')}

function collection(s,n){return s[n]??=([])}
const id=()=>crypto.randomUUID(),date=()=>new Date().toISOString();
function err(msg){throw Error(msg)}
function requireText(v,n=3){return typeof v==='string'&&v.trim().length>=n}
function item(arr,pk){const x=arr.find(x=>String(x.id)===String(pk));if(!x)err('Record not found');return x}
const tokens=new Map();
async function hash(text,salt){
 const raw=await crypto.subtle.importKey('raw',new TextEncoder().encode(text),'PBKDF2',false,['deriveBits']);
 const bytes=await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:new TextEncoder().encode(salt),iterations:210000},raw,256);
 return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('')
}
function user(headers){const token=headers?.Authorization?.slice(7);let u=tokens.get(token);if(!u)err('Sign in first');return u}
function role(headers){const token=headers?.Authorization?.slice(7);if(token==='local-finance-demo')return 'finance';if(token==='local-employee-demo')return 'employee';err('Invalid demo access token')}
const docsFor=r=>[...policies,...(db().knowledgeDocs||[])].filter(p=>p.role==='all'||p.role===r);
function extract(text){
 const fields={};for(const line of text.split('\n')){const i=line.indexOf(':');if(i!==-1)fields[line.slice(0,i).trim().toLowerCase()]=line.slice(i+1).trim()}
 const val=(...ks)=>ks.map(k=>fields[k]).find(Boolean)||'',decimal=v=>/^\d+,\d{2}$/.test(v)?v.replace(',','.'):v;
 return {type:/^\s*(receipt|bon|quittung|reçu)\b/im.test(text)?'receipt':/^\s*(invoice|factuur|rechnung|facture)\b/im.test(text)?'invoice':'unknown',vendor:val('vendor','supplier','leverancier','lieferant','fournisseur'),document_number:val('invoice number','receipt number','factuurnummer','rechnungsnummer','bonnummer','numéro de facture','numéro de reçu'),date:val('date','datum'),currency:val('currency','valuta','währung','devise'),net:decimal(val('net','netto')),vat:decimal(val('vat','tax','btw','mwst','tva')),total:decimal(val('total','totaal','gesamt')),description:val('description','omschrijving','beschreibung')}
}
function checks(d,rows){
 let errors=[];for(const k of ['vendor','document_number','date','currency','net','vat','total'])if(!d[k])errors.push('Missing '+k);
 if(!['invoice','receipt'].includes(d.type))errors.push('Unknown document type');
 if(d.currency!=='EUR')errors.push('Currency must be EUR');
 const validDate=/^\d{4}-\d{2}-\d{2}$/.test(d.date)&&!Number.isNaN(Date.parse(d.date))&&new Date(d.date).toISOString().slice(0,10)===d.date;
 if(!validDate)errors.push('Date must be YYYY-MM-DD');
 const issue=amountError(d);
 if(issue)errors.push(issue);
 const gl=[['cleaning','6100'],['schoonmaak','6100'],['reinigung','6100'],['nettoyage','6100'],['repair','6200'],['reparatie','6200'],['reparatur','6200'],['réparation','6200'],['office','6300'],['kantoor','6300'],['büro','6300'],['bureau','6300'],['travel','6400'],['reis','6400'],['reise','6400'],['voyage','6400']].find(([w])=>(d.description||'').toLowerCase().includes(w))?.[1]||null;
 if(!gl)errors.push('No GL suggestion; manual review required');
 if(d.vendor&&d.document_number&&rows.some(x=>x.id!==d.id&&x.vendor===d.vendor&&x.document_number===d.document_number))errors.push('Possible duplicate');
 return {...d,errors,gl_account:gl}
}
async function readFile(file){
 if(!file||file.size>10*1024*1024)err('Upload a file under 10 MB');
 if(/\.(txt|md)$/i.test(file.name))return file.text();
 if(/\.pdf$/i.test(file.name)){
  const pdfjs=await import('pdfjs-dist');
  const {default:worker}=await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
  pdfjs.GlobalWorkerOptions.workerSrc=worker;
  const pdf=await pdfjs.getDocument({data:await file.arrayBuffer()}).promise;
  if(pdf.numPages>30)err('PDF page limit is 30');
  let text=[],ocr=null,scans=0;
  try{for(let i=1;i<=pdf.numPages;i++){const page=await pdf.getPage(i),content=await page.getTextContent();let part=content.items.map(x=>x.str+(x.hasEOL?'\n':' ')).join('');if(!part.trim()){if(++scans>8)err('Scanned PDF OCR limit: eight pages');const view=page.getViewport({scale:1.6});if(view.width*view.height>5000000)err('PDF page dimensions too large');if(!ocr){const {createWorker}=await import('tesseract.js');ocr=await createWorker('eng')}const canvas=document.createElement('canvas');canvas.width=Math.ceil(view.width);canvas.height=Math.ceil(view.height);await page.render({canvasContext:canvas.getContext('2d'),viewport:view}).promise;part=(await ocr.recognize(canvas)).data.text;canvas.width=canvas.height=0}text.push(part)}return text.join('\n')}finally{if(ocr)await ocr.terminate();await pdf.destroy()}
 }
 if(/\.(png|jpe?g)$/i.test(file.name)){
  const {createWorker}=await import('tesseract.js');
  const worker=await createWorker('eng');try{return (await worker.recognize(file)).data.text}finally{await worker.terminate()}
 }err('Unsupported file type')
}
let embeddingPipeline,genPipeline;
async function embed(text){
 if(!embeddingPipeline){
  embeddingPipeline=import('@huggingface/transformers').then(({pipeline})=>pipeline('feature-extraction','Xenova/all-MiniLM-L6-v2',{dtype:'q8',device:'wasm'})).catch(e=>{embeddingPipeline=null;throw e})
 }
 const pipe=await embeddingPipeline;return Array.from((await pipe(text,{pooling:'mean',normalize:true})).data)
}
async function generate(prompt){
 if(!genPipeline){
  genPipeline=import('@huggingface/transformers').then(({pipeline})=>pipeline('text-generation','onnx-community/SmolLM2-135M-Instruct-ONNX-MHA',{dtype:'q4',device:'wasm'})).catch(e=>{genPipeline=null;throw e})
 }
 const pipe=await genPipeline;const out=await pipe([{role:'user',content:prompt}],{max_new_tokens:120,do_sample:false,return_full_text:false});
 const value=out[0]?.generated_text;
 if(typeof value==='string')return value.trim();
 if(Array.isArray(value))return String(value.at(-1)?.content||'').trim();
 err('Local model did not return text')
}
const stop=new Set('a an the is are was were to do does i my you our we what when where how which within in on of for and or it must can should be about me please with tell policy policies'.split(' '));
function terms(text){return new Set((text.toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>!stop.has(w)).map(w=>w.length>4&&w.endsWith('s')?w.slice(0,-1):w))}
const overlap=(a,b)=>[...a].filter(w=>b.has(w)).length;
const embeddings=new Map();
function policyEmbedding(d){const k=d.id+'|'+d.text;if(!embeddings.has(k))embeddings.set(k,embed(d.text).catch(e=>{embeddings.delete(k);throw e}));return embeddings.get(k)}
function rankKeyword(q,docs){const a=terms(q);return docs.map(d=>({...d,score:overlap(a,terms(d.title+' '+d.text))})).sort((a,b)=>b.score-a.score).filter(d=>d.score>0)}
async function retrieve(q,r,mode){
 const docs=docsFor(r),lex=rankKeyword(q,docs);
 if(mode==='keyword')return {sources:lex.slice(0,3),label:'keyword evidence',notice:null};
 try{
  const qv=await embed(q),vectors=await Promise.all(docs.map(policyEmbedding));
  const semantic=docs.map((d,i)=>({...d,score:qv.reduce((sum,v,k)=>sum+v*vectors[i][k],0)})).sort((a,b)=>b.score-a.score);
  let ranks=new Map();for(const [list,weight] of [[semantic,1],[lex,1.25]])for(const [i,d] of list.entries())ranks.set(d.id,(ranks.get(d.id)||0)+weight/(60+i+1));
  return {sources:docs.filter(d=>ranks.has(d.id)).sort((a,b)=>ranks.get(b.id)-ranks.get(a.id)).slice(0,3),label:'semantic evidence',notice:null};
 }catch{return {sources:lex.slice(0,3),label:'keyword evidence',notice:'Semantic model unavailable. Showing exact keyword evidence instead.'}}
}
function quoteAnswer(q,sources){
 const a=terms(q),matches=sources.flatMap(d=>d.text.split(/(?<=[.!?])\s+/).map(sentence=>({sentence,score:overlap(a,terms(sentence)),id:d.id}))).filter(x=>x.score>0).sort((a,b)=>b.score-a.score);
 if(!matches.length)return {answer:'No matching evidence in the authorized policies.',label:'no matching evidence'};
 const best=matches[0].score;
 return {answer:matches.filter(x=>x.score>=Math.max(1,best-1)).slice(0,3).map(x=>x.sentence+' ['+x.id+']').join('\n\n')};
}
const cities={amsterdam:{activities:['Canal walk','Museum district','Vondelpark'],daily:85},lisbon:{activities:['Alfama walk','Belém visit','Riverfront'],daily:65},berlin:{activities:['Museum Island','Tiergarten','East Side Gallery'],daily:75}};
export async function browserApi(path,opts={}){
 // Every participating writer must take the same lock before reading a
 // snapshot. Reject contention instead of replaying a stale human action.
 if(opts.method && opts.method!=='GET' && navigator.locks?.request){
  return navigator.locks.request(key,{mode:'exclusive',ifAvailable:true},lock=>{
   if(!lock)err('Workspace busy. Wait for the other write to finish, then reload and review before retrying.');
   return execute(path,opts);
  });
 }
 return execute(path,opts);
}

async function execute(path,opts){
 const method=opts.method||'GET',b=opts.body||{},h=opts.headers||{},u=new URL(path,'https://local.invalid/'),parts=u.pathname.split('/').filter(Boolean),[module,resource,pk,action]=parts;
 // A model, upload or API call can finish after a different tab saved data.
 // Reject a stale snapshot instead of replacing newer records.
 const before=localStorage.getItem(key);
 function save(s){
   if(localStorage.getItem(key)!==before)err('Workspace changed during this operation. Refresh and retry.');
   localStorage.setItem(key,JSON.stringify(s));
 }
 const s=JSON.parse(before||'{}'),list=n=>collection(s,n),insert=(n,v)=>{const row={id:id(),...v};list(n).push(row);save(s);return row};
 if(resource==='health')return {status:'ok',mode:'browser'};
 if(method==='GET'){
  if(path==='discovery/activity')return {count:list('requirements').length};
  if(path==='review/activity')return {count:list('reviews').filter(r=>['pending','correction_requested'].includes(r.status)).length};
  if(path==='eval/activity')return {count:list('runs').length};
  if(path==='deployment/api/activity')return {count:list('tasks').filter(t=>!t.done).length};
 }
 if(module==='discovery'){
  if(resource==='workspace'||resource==='export')return {requirements:list('requirements'),interviews:list('interviews'),kpis:list('kpis'),risks:list('risks')};
  if(['requirements','risks'].includes(resource)&&method==='PUT'){const x=item(list(resource),pk);Object.assign(x,b,{id:pk});save(s);return x}
  if(['requirements','interviews','kpis','risks'].includes(resource)&&method==='POST')return insert(resource,{...b,...(resource==='interviews'?{date:date()}:{})})
 }
 if(module==='review'){
  const rows=list('reviews'),hist=list('history');
  if(method==='GET'&&resource==='reviews'&&!pk)return [...rows].reverse();
  if(method==='GET'&&action==='history'){item(rows,pk);return hist.filter(x=>x.review_id===pk)}
  if(method==='POST'&&((resource==='reviews'&&!pk)||resource==='upload')){
   const txt=resource==='upload'?await readFile(b.get('file')):b.text;
   if(!requireText(txt,1))err('No document text');
   if(txt.length>100000)err('Extracted text exceeds 100,000 characters');
   return insert('reviews',{revision:0,status:'pending',...checks(extract(txt),rows)})
  }
  if(method==='PUT'&&pk){
   const row=item(rows,pk);if(!['pending','correction_requested'].includes(row.status))err('This decision is final');
   if(!requireText(b.reason)||b.reason.trim().length>1000)err('A correction reason of 3–1,000 characters is required');
   const reason=b.reason.trim();
   const fields=['type','vendor','document_number','date','currency','net','vat','total','description'];
   const data=Object.fromEntries(fields.map(field=>[field,b[field]?.trim()||'']));
   Object.assign(row,checks({...data,id:pk,status:'pending',revision:nextRevision(row,b)},rows));
   hist.push({id:id(),review_id:pk,action:'corrected',reason,timestamp:date()});save(s);return row
  }
  if(method==='POST'&&action==='decision'){
   const row=item(rows,pk);if(row.status!=='pending')err('Decision is already final');
   if(!requireText(b.reason)||b.reason.trim().length>1000)err('A decision reason of 3–1,000 characters is required');if(b.action==='approved'&&row.errors.length)err('Resolve errors before approving');
   if(!['approved','rejected','correction_requested'].includes(b.action))err('Invalid decision');
   row.revision=nextRevision(row,b);row.status=b.action;hist.push({id:id(),review_id:pk,action:b.action,reason:b.reason.trim(),timestamp:date()});save(s);return row
  }
 }
 if(module==='integration'){
  const users=list('users'),posts=list('posts');
  if(resource==='users'&&method==='POST'){
   if(!requireText(b.password,12)||!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(b.email))err('Valid email and 12-character password required');
   const email=b.email.toLowerCase();if(users.some(u=>u.email===email))err('Email already registered');
   const salt=id();const row=insert('users',{email,salt,password_hash:await hash(b.password,salt)});return{id:row.id,email:row.email}
  }
  if(resource==='login'){
   const email=b.get('username').toLowerCase(),pw=b.get('password'),account=users.find(x=>x.email===email);
   if(!account||await hash(pw,account.salt)!==account.password_hash)err('Invalid credentials');
   const token=id();tokens.set(token,{id:account.id,email:account.email});return{access_token:token,token_type:'bearer'}
  }
  const me=user(h);if(resource==='me')return me;
  const view=p=>({id:p.id,title:p.title,content:p.content,owner_id:p.owner_id,votes:p.voters.length});
  if(resource==='posts'&&!pk&&method==='GET')return posts.filter(p=>p.title.toLowerCase().includes((u.searchParams.get('search')||'').toLowerCase())).slice(Number(u.searchParams.get('offset')||0),Number(u.searchParams.get('offset')||0)+Math.min(100,Number(u.searchParams.get('limit')||100))).map(view);
  if(resource==='posts'&&!pk&&method==='POST')return view(insert('posts',{...b,owner_id:me.id,voters:[]}));
  const post=item(posts,pk);
  if(action==='vote'){
   post.voters=post.voters.filter(v=>v!==me.id);if(method==='PUT')post.voters.push(me.id);save(s);return view(post)
  }
  if(post.owner_id!==me.id)err('Not owner');
  if(method==='DELETE'){s.posts=posts.filter(x=>x.id!==pk);save(s);return{deleted:pk}}
  if(method==='PUT'){Object.assign(post,{title:b.title,content:b.content});save(s);return view(post)}
 }
 if(module==='rag'){
  const r=role(h);
  if((resource==='documents'||resource==='upload')&&method==='POST'){
   if(r!=='finance')err('Finance workspace required for ingestion');
   let payload=b;
   if(resource==='upload'){const f=b.get('file');payload={title:b.get('title'),role:b.get('role'),links:String(b.get('links')||'').split(',').map(x=>x.trim()).filter(Boolean),text:await readFile(f),kind:/\.pdf$/i.test(f.name)?'pdf':/\.(png|jpe?g)$/i.test(f.name)?'image':'text'}}
   const {title,text,role:visibility,links=[],kind='text'}=payload;
   if(!requireText(title,3)||!requireText(text,10)||text.length>60000||title.length>120||!['all','finance'].includes(visibility)||links.length>8)err('Invalid document details');
   const allowed=new Set(docsFor('finance').filter(d=>visibility==='finance'||d.role==='all').map(d=>d.id));
   if(links.some(x=>!allowed.has(x)))err('Link targets must be existing authorized documents');
   if(list('knowledgeDocs').length>=50)err('Workspace limit: 50 added documents');
   return insert('knowledgeDocs',{id:'doc-'+id().slice(0,16),title,text,role:visibility,links,kind});
  }
  if(resource==='documents')return docsFor(r);
  if(resource==='traces')return list('traces').filter(x=>x.role===r).reverse();
  if(resource==='ask'){
   if(!requireText(b.question,2)||b.question.length>2000)err('Question must have 2–2000 characters');
   const start=performance.now();let question=b.question,retrieved=await retrieve(question,r,b.mode==='semantic'?'semantic':'keyword'),sources=retrieved.sources,quoted=quoteAnswer(question,sources);let graph=[],steps=[];
   if(b.mode==='corrective'){
    steps=['Retrieve authorized evidence','Grade lexical relevance'];
    if(quoted.label==='no matching evidence'){
     const aliases={reimburse:'expense receipt',reimbursement:'expense receipt',vacation:'annual leave',phishing:'suspicious email',bookkeeping:'GL account',bill:'invoice'};
     question+=' '+[...terms(question)].filter(x=>aliases[x]).map(x=>aliases[x]).join(' ');
     retrieved=await retrieve(question,r,'keyword');sources=retrieved.sources;quoted=quoteAnswer(question,sources);
     steps.push('Expand query with known synonyms','Retrieve again');
    }
    steps.push('Return cited evidence or abstain');
   }
   if(b.mode==='graph'){
    const docs=docsFor(r),map=new Map(docs.map(d=>[d.id,d])),adj=new Map(docs.map(d=>[d.id,new Set()]));
    for(const d of docs)for(const link of d.links||[])if(map.has(link)){adj.get(d.id).add(link);adj.get(link).add(d.id)}
    let front=sources.map(d=>d.id),seen=new Set(front);
    for(let hop=1;hop<=2;hop++){const next=[];for(const from of front)for(const to of adj.get(from)||[])if(!seen.has(to)&&graph.length<8){seen.add(to);next.push(to);graph.push({from,to,hop});sources.push(map.get(to))}front=next}
    steps=['Retrieve matching evidence','Expand authorized links','Return cited evidence and linked context'];
   }
   const elapsed=Math.round(performance.now()-start),trace=insert('traces',{role:r,latency_ms:elapsed,sources:JSON.stringify(sources.map(d=>d.id)),status:'ok'});
   return {answer:quoted.answer,answer_mode:quoted.label||retrieved.label,notice:retrieved.notice,sources:sources.map(d=>({...d,excerpt:d.text.slice(0,800)})),latency_ms:elapsed,role:r,trace_id:trace.id,graph,steps}
  }
 }
 if(module==='agents'){
  if(h['X-Workspace-Key']!=='local-agent-demo')err('Invalid demo workspace key');
  if(resource==='chat'){
   if(method==='GET')return item(list('chatThreads'),pk);
   if(!requireText(b.message,1)||b.message.length>2000)err('Enter a message');
   const row=b.thread_id?item(list('chatThreads'),b.thread_id):{id:id(),messages:[],active_tool:null};
   if(row.messages.length>=40)err('Start a new chat after 20 turns');
   const m=b.message.trim().match(/^(?:calculate\s+)?(-?\d{1,12}(?:\.\d{1,8})?)\s*([+*/-])\s*(-?\d{1,12}(?:\.\d{1,8})?)$/i);
   let response,tool;
   if(m){let a=Number(m[1]),v=Number(m[3]);const result=m[2]==='+'?a+v:m[2]==='-'?a-v:m[2]==='*'?a*v:v===0?NaN:a/v;response=Number.isFinite(result)?m[1]+' '+m[2]+' '+m[3]+' = '+Number(result.toPrecision(12)):'Arithmetic error: division by zero';tool='calculator'}
   else if(b.use_model){response=await generate('Answer the last user message concisely. Conversation: '+JSON.stringify([...row.messages.slice(-8),{role:'user',content:b.message}]));tool='on-device model'}
   else{response=row.messages.filter(x=>x.role==='user').length?'Previous user message: '+row.messages.filter(x=>x.role==='user').at(-1).content+'\nEnable local model to generate an AI answer.':'Try calculate 25 * 4, or enable the on-device model.';tool='browser memory demo (no LLM)'}
   row.messages.push({role:'user',content:b.message},{role:'assistant',content:response});row.active_tool=tool;row.thread_id=row.id;row.execution='Browser-local chat';if(!b.thread_id)list('chatThreads').push(row);save(s);return row;
  }
  if(resource==='writer'&&method==='POST'){
   if(!requireText(b.topic,3)||!requireText(b.notes,10)||b.notes.length>4000)err('Topic and source notes required');
   const outline='Introduction: '+b.topic+'\nKey facts from your notes\nConclusion and next steps';
   const draft=b.topic+'\n\n'+b.notes.trim();
   const final=b.use_model?await generate('Write a concise article titled '+b.topic+' using only source notes: '+b.notes):draft;
   return {outline,draft,critique:'Human review needed: verify every claim against the notes.',final,stages:['outline','draft','review','revise'],execution:b.use_model?'On-device model draft':'Browser template (no LLM)',notice:'Review the draft before publication.'};
  }
  if(resource==='threads'&&method==='POST'&&!pk){
   const req=b.request.toLowerCase(),destination=Object.keys(cities).find(x=>req.includes(x)),days=Math.min(7,Math.max(1,Number(req.match(/(\d+)\s*days?/i)?.[1]||1)));
   const c=cities[destination],itinerary=c?{destination,days:Array.from({length:days},(_,i)=>({day:i+1,activity:c.activities[i%c.activities.length]})),estimated_local_demo_eur:days*c.daily,note:'Local sample catalog. No bookings made.'}:{error:'Supported cities: Amsterdam, Lisbon, Berlin.'};
   const row=insert('threads',{route:{destination:destination||'unknown',days},itinerary,pending:!!c,result:c?null:'Unsupported request'});return{...row,thread_id:row.id}
  }
  const row=item(list('threads'),decodeURIComponent(pk));
  if(action==='decision'){if(!row.pending)err('No pending approval');row.pending=false;row.result=b.approve?'Approved itinerary; no bookings made':'Rejected';save(s)}
  return {...row,thread_id:row.id}
 }
 if(module==='eval'){
  if(resource==='runs')return [...list('runs')].reverse();
  if(resource==='feedback'&&method==='GET')return [...list('feedback')].reverse();
  if(resource==='feedback'&&method==='POST'){const run=item(list('runs'),b.run_id);if(!validFeedback(b,run))err('Review a valid case with reason');return insert('feedback',{run_id:b.run_id,case_id:b.case_id,rating:b.rating,reason:b.reason.trim(),timestamp:date()})}
  if(resource==='run'){
   if(!validRun(b))err('Invalid experiment mode, variant or repository');
   const results=[],variant=b.variant||'structured';
   const evidence=b.repository?await repositoryEvidence(b.repository):null;
   const cases=evidence?[{input:evidence.input,expected:evidence.expected}]:dataset;
   for(const [i,c] of cases.entries()){
    const start=performance.now();
    let output=b.mode==='llm'?await generate((variant==='compact'?'Return exactly one bullet per commit: - summary [id]. ':'Copy IDs and summary words exactly after removing conventional prefixes. Use - summary [id]. ')+'Do not add facts. Return no bullets for an empty list. Commits: '+JSON.stringify(c.input)):task(c.input);
    if(b.mode==='regression'&&i===0)output='- Fabricated change [unknown]';
    results.push({case_id:i+1,input:c.input,expected:c.expected,output,latency_ms:Math.round(performance.now()-start),scores:scorers({...c,output})})
   }
   const averages=Object.fromEntries(['accuracy','completeness','formatting'].map(k=>[k,results.reduce((a,r)=>a+r.scores[k],0)/results.length]));
   return insert('runs',{mode:b.mode,variant,source:evidence?{repo:evidence.repo,description:evidence.source,notice:evidence.notice,total:evidence.total}:null,timestamp:date(),results,averages,passed:Object.values(averages).every(x=>x===1)})
  }
 }
 if(module==='deployment'&&resource==='api'&&pk==='media'){
  const {mediaList,mediaAdd}=await import('./media-store.js');
  if(method==='GET')return mediaList();
  if(method==='POST')return mediaAdd(String(b.get('title')||''),b.get('file'));
 }
 if(module==='deployment'&&resource==='api'&&pk==='tasks'){
  if(method==='GET')return list('tasks');
  if(method==='POST')return insert('tasks',{title:b.title,done:false});
  if(method==='PATCH'){const row=item(list('tasks'),action);row.done=true;save(s);return row}
 }
 err('Browser operation not supported')
}
