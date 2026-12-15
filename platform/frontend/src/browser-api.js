/**
 * GitHub Pages execution engine: real local data operations, no server.
 * This is deliberately separate from the Docker API implementations.
 * Browser storage does not provide enterprise security or server isolation.
 */
import policies from '../../../04-enterprise-rag/policies.json';
import {dataset,task,scorers} from '../../../06-ai-evaluations/changelog.mjs';

const key='fde-workbench-v1';
function db(){return JSON.parse(localStorage.getItem(key)||'{}')}
function save(s){localStorage.setItem(key,JSON.stringify(s))}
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
const docsFor=r=>policies.filter(p=>p.role==='all'||p.role===r);
function extract(text){
 const fields={};for(const line of text.split('\n')){const i=line.indexOf(':');if(i!==-1)fields[line.slice(0,i).trim().toLowerCase()]=line.slice(i+1).trim()}
 return {type:/^\s*receipt\b/im.test(text)?'receipt':/^\s*invoice\b/im.test(text)?'invoice':'unknown',vendor:fields.vendor||fields.supplier||'',document_number:fields['invoice number']||fields['receipt number']||'',date:fields.date||'',currency:fields.currency||'',net:fields.net||'',vat:fields.vat||fields.tax||'',total:fields.total||'',description:fields.description||''}
}
function checks(d,rows){
 let errors=[];for(const k of ['vendor','document_number','date','currency','net','vat','total'])if(!d[k])errors.push('Missing '+k);
 if(!['invoice','receipt'].includes(d.type))errors.push('Unknown document type');
 if(d.currency!=='EUR')errors.push('Currency must be EUR');
 const validDate=/^\d{4}-\d{2}-\d{2}$/.test(d.date)&&!Number.isNaN(Date.parse(d.date))&&new Date(d.date).toISOString().slice(0,10)===d.date;
 if(!validDate)errors.push('Date must be YYYY-MM-DD');
 const cents=v=>/^\d+(\.\d{1,2})?$/.test(v||'')?Math.round(Number(v)*100):NaN;
 const [n,v,t]=[d.net,d.vat,d.total].map(cents);
 if(![n,v,t].every(Number.isSafeInteger))errors.push('Invalid decimal amounts');else if(n+v!==t)errors.push('Net + VAT does not equal total');
 const gl=[['cleaning','6100'],['repair','6200'],['office','6300'],['travel','6400']].find(([w])=>(d.description||'').toLowerCase().includes(w))?.[1]||null;
 if(!gl)errors.push('No GL suggestion; manual review required');
 if(d.vendor&&d.document_number&&rows.some(x=>x.id!==d.id&&x.vendor===d.vendor&&x.document_number===d.document_number))errors.push('Possible duplicate');
 return {...d,errors,gl_account:gl}
}
async function readFile(file){
 if(!file||file.size>10*1024*1024)err('Upload a file under 10 MB');
 if(/\.txt$/i.test(file.name))return file.text();
 if(/\.pdf$/i.test(file.name)){
  const pdfjs=await import('pdfjs-dist');
  const {default:worker}=await import('pdfjs-dist/build/pdf.worker.min.mjs?url');
  pdfjs.GlobalWorkerOptions.workerSrc=worker;
  const pdf=await pdfjs.getDocument({data:await file.arrayBuffer()}).promise;
  if(pdf.numPages>30)err('PDF page limit is 30');
  let text=[];for(let i=1;i<=pdf.numPages;i++){const page=await pdf.getPage(i),content=await page.getTextContent();text.push(content.items.map(x=>x.str+(x.hasEOL?'\n':' ')).join(''))}
  await pdf.destroy();if(!text.join('').trim())err('Scanned PDF: convert to an image for OCR');return text.join('\n')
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
 const method=opts.method||'GET',b=opts.body||{},h=opts.headers||{},u=new URL(path,'https://local.invalid/'),parts=u.pathname.split('/').filter(Boolean),[module,resource,pk,action]=parts;
 const s=db(),list=n=>collection(s,n),insert=(n,v)=>{const row={id:id(),...v};list(n).push(row);save(s);return row};
 if(resource==='health')return {status:'ok',mode:'browser'};
 if(module==='discovery'){
  if(resource==='workspace'||resource==='export')return {requirements:list('requirements'),interviews:list('interviews'),kpis:list('kpis')};
  if(resource==='requirements'&&method==='PUT'){const x=item(list(resource),pk);Object.assign(x,b,{id:pk});save(s);return x}
  if(['requirements','interviews','kpis'].includes(resource)&&method==='POST')return insert(resource,{...b,...(resource==='interviews'?{date:date()}:{})})
 }
 if(module==='review'){
  const rows=list('reviews'),hist=list('history');
  if(method==='GET'&&resource==='reviews'&&!pk)return [...rows].reverse();
  if(method==='GET'&&action==='history')return hist.filter(x=>x.review_id===pk);
  if(method==='POST'&&((resource==='reviews'&&!pk)||resource==='upload')){
   const txt=resource==='upload'?await readFile(b.get('file')):b.text;
   if(!requireText(txt,1))err('No document text');
   return insert('reviews',{status:'pending',...checks(extract(txt),rows)})
  }
  if(method==='PUT'&&pk){
   const row=item(rows,pk);if(!['pending','correction_requested'].includes(row.status))err('This decision is final');
   if(!requireText(b.reason))err('Correction reason required');
   const {reason,...data}=b;Object.assign(row,checks({...data,id:pk,status:'pending'},rows));
   hist.push({id:id(),review_id:pk,action:'corrected',reason,timestamp:date()});save(s);return row
  }
  if(method==='POST'&&action==='decision'){
   const row=item(rows,pk);if(row.status!=='pending')err('Decision is already final');
   if(!requireText(b.reason))err('Decision reason required');if(b.action==='approved'&&row.errors.length)err('Resolve errors before approving');
   if(!['approved','rejected','correction_requested'].includes(b.action))err('Invalid decision');
   row.status=b.action;hist.push({id:id(),review_id:pk,action:b.action,reason:b.reason,timestamp:date()});save(s);return row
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
  if(resource==='posts'&&!pk&&method==='GET')return posts.map(view);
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
  const r=role(h);if(resource==='documents')return docsFor(r);
  if(resource==='traces')return list('traces').filter(x=>x.role===r).reverse();
  if(resource==='ask'){
   if(!requireText(b.question,2)||b.question.length>2000)err('Question must have 2–2000 characters');
   const start=performance.now(),retrieved=await retrieve(b.question,r,b.mode==='semantic'?'semantic':'keyword'),sources=retrieved.sources,quoted=quoteAnswer(b.question,sources);
   const elapsed=Math.round(performance.now()-start),trace=insert('traces',{role:r,latency_ms:elapsed,sources:JSON.stringify(sources.map(d=>d.id)),status:'ok'});
   return {answer:quoted.answer,answer_mode:quoted.label||retrieved.label,notice:retrieved.notice,sources:sources.map(d=>({...d,excerpt:d.text})),latency_ms:elapsed,role:r,trace_id:trace.id}
  }
 }
 if(module==='agents'){
  if(h['X-Workspace-Key']!=='local-agent-demo')err('Invalid demo workspace key');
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
  if(resource==='feedback'&&method==='POST'){const run=item(list('runs'),b.run_id);if(!run.results.some(c=>c.case_id===b.case_id)||!requireText(b.reason))err('Review a valid case with reason');return insert('feedback',{...b,timestamp:date()})}
  if(resource==='run'){
   const results=[];
   for(const [i,c] of dataset.entries()){
    const start=performance.now();
    let output=b.mode==='llm'?await generate('Rewrite each commit as a bullet - summary [id]. Do not add facts. Return no bullets for an empty list. Commits: '+JSON.stringify(c.input)):task(c.input);
    if(b.mode==='regression'&&i===0)output='- Fabricated change [unknown]';
    results.push({case_id:i+1,input:c.input,expected:c.expected,output,latency_ms:Math.round(performance.now()-start),scores:scorers({...c,output})})
   }
   const averages=Object.fromEntries(['accuracy','completeness','formatting'].map(k=>[k,results.reduce((a,r)=>a+r.scores[k],0)/results.length]));
   return insert('runs',{mode:b.mode,timestamp:date(),results,averages,passed:Object.values(averages).every(x=>x===1)})
  }
 }
 if(module==='deployment'&&resource==='api'&&pk==='tasks'){
  if(method==='GET')return list('tasks');
  if(method==='POST')return insert('tasks',{title:b.title,done:false});
  if(method==='PATCH'){const row=item(list('tasks'),action);row.done=true;save(s);return row}
 }
 err('Browser operation not supported')
}
