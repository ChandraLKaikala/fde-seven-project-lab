import {createReadStream} from 'node:fs';
import {createInterface} from 'node:readline';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {randomUUID} from 'node:crypto';
import {dataset,task,scorers} from './changelog.mjs';
import {llmTask} from './llm-task.mjs';
import {repositoryEvidence} from './github-changelog.mjs';
const DATA=process.env.EVAL_DATA_DIR||'./data';
await fs.mkdir(DATA,{recursive:true});
let busy=false;
const send=(res,status,value)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(value))};
async function read(req){let size=0,parts=[];for await(const b of req){size+=b.length;if(size>100000)throw Error('Request too large');parts.push(b)}return JSON.parse(Buffer.concat(parts).toString()||'{}')}
async function lines(name){try{return (await fs.readFile(path.join(DATA,name),'utf8')).split('\n').filter(Boolean).map(JSON.parse)}catch(e){if(e.code==='ENOENT')return [];throw e}}
async function append(name,item){await fs.appendFile(path.join(DATA,name),JSON.stringify(item)+'\n')}
// One writer per local evaluation service. Rebuild the count on restart
// without retaining historical model outputs in memory.
let completed = 0;
try {
  const input = createReadStream(path.join(DATA, 'runs.jsonl'));
  for await (const line of createInterface({input, crlfDelay: Infinity})) {
    if (!line.trim()) continue;
    const report = JSON.parse(line);
    if (!report.id || !Array.isArray(report.results)) throw Error('Invalid run history');
    completed++;
  }
} catch (err) {
  if (err.code !== 'ENOENT') throw err;
}
const srv=http.createServer(async(req,res)=>{
 const url=new URL(req.url,'http://localhost');
 try{
 if(req.method==='GET'&&url.pathname==='/health')return send(res,200,{status:'ok'});
 if(req.method==='GET'&&url.pathname==='/activity')return send(res,200,{count:completed});
 if(req.method==='GET'&&url.pathname==='/dataset')return send(res,200,dataset);
 if(req.method==='GET'&&url.pathname==='/runs')return send(res,200,(await lines('runs.jsonl')).reverse().slice(0,100));
 if(req.method==='GET'&&url.pathname==='/feedback')return send(res,200,(await lines('feedback.jsonl')).reverse().slice(0,100));
 if(req.method==='POST'&&url.pathname==='/run'){
   const body=await read(req);if(!['reference','llm','regression'].includes(body.mode))return send(res,422,{error:'Choose reference, llm or regression'});
   const variant=body.variant||'structured';
   if(!['structured','compact'].includes(variant))return send(res,422,{error:'Unknown prompt variant'});
   if(busy)return send(res,409,{error:'Evaluation already running'});
   busy=true;
   try{
    const results=[];
    let evidence=null;
    if(body.repository){try{evidence=await repositoryEvidence(body.repository)}catch(e){return send(res,422,{error:e.message})}}
    const cases=evidence?[{input:evidence.input,expected:evidence.expected}]:dataset;
    for(const [i,c] of cases.entries()){
      const start=performance.now();let output=body.mode==='llm'?await llmTask(c.input,variant):task(c.input);
      if(body.mode==='regression'&&i===0)output='- Fabricated change [unknown]';
      results.push({case_id:i+1,input:c.input,expected:c.expected,output,latency_ms:Math.round(performance.now()-start),scores:scorers({...c,output})});
    }
    const averages=Object.fromEntries(['accuracy','completeness','formatting'].map(k=>[k,results.reduce((s,r)=>s+r.scores[k],0)/results.length]));
    const report={id:randomUUID(),timestamp:new Date().toISOString(),mode:body.mode,variant,source:evidence?{repo:evidence.repo,description:evidence.source,notice:evidence.notice,total:evidence.total} : null,averages,results,passed:Object.values(averages).every(x=>x===1)};
    await append('runs.jsonl',report);completed++;return send(res,201,report);
   }finally{busy=false}
 }
 if(req.method==='POST'&&url.pathname==='/feedback'){
   const b=await read(req);const runs=await lines('runs.jsonl');const run=runs.find(r=>r.id===b.run_id);
   if(!run||!run.results.some(c=>c.case_id===b.case_id)||!['pass','fail'].includes(b.rating)||typeof b.reason!=='string'||b.reason.trim().length<3)return send(res,422,{error:'Valid run, case, rating and reason required'});
   const entry={id:randomUUID(),run_id:b.run_id,case_id:b.case_id,rating:b.rating,reason:b.reason.slice(0,2000),timestamp:new Date().toISOString()};
   await append('feedback.jsonl',entry);return send(res,201,entry);
 }
 return send(res,404,{error:'Not found'});
 }catch(e){console.error(e.message);return send(res,503,{error:'Unable to complete experiment. If using local LLM, check Ollama.'})}
});
srv.listen(Number(process.env.PORT||8006),'0.0.0.0');
