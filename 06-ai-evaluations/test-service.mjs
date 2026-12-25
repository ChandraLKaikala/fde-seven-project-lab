import test from 'node:test';
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {scoreReport} from './changelog.mjs';

test('malformed requests do not create experiments or truncate feedback',async t=>{
 const data=await mkdtemp(join(tmpdir(),'fde-eval-'));
 Object.assign(process.env,{EVAL_DATA_DIR:data,PORT:'0',EVAL_BIND:'127.0.0.1'});
 const {default:server}=await import('./server.mjs');
 t.after(async()=>{
  await new Promise(resolve=>server.close(resolve));
  await rm(data,{recursive:true,force:true});
 });
 if(!server.listening)await once(server,'listening');
 const base='http://127.0.0.1:'+server.address().port;
 const post=(path,body)=>fetch(base+path,{method:'POST',body,headers:{'Content-Type':'application/json'}});
 const get=async path=>(await fetch(base+path)).json();
 for(const [body,status] of [['{',400],['null',422],['[]',422],['x'.repeat(100001),413],
     ['{"mode":"reference","variant":false}',422],['{"mode":"reference","repository":[]}',422]]){
  assert.equal((await post('/run',body)).status,status);
 }
 assert.deepEqual(await get('/activity'),{count:0});
 const response=await post('/run','{"mode":"reference"}');
 assert.equal(response.status,201);
 const run=await response.json();
 assert.deepEqual(await get('/activity'),{count:1});
 const report=scoreReport(run);
 assert.equal(report.cases,5);
 assert.deepEqual(Object.keys(report.results[0]),['id','scores']);
 assert.deepEqual(report.averages,{accuracy:1,completeness:1,formatting:1});
 assert.throws(()=>scoreReport({...run,averages:{...run.averages,accuracy:null}}));
 const feedback={run_id:run.id,case_id:1,rating:'pass',reason:'Reviewed'};
 for(const change of [{reason:'x'.repeat(2001)},{reason:'   '},{case_id:8},{rating:'maybe'}]){
  assert.equal((await post('/feedback',JSON.stringify({...feedback,...change}))).status,422);
 }
 assert.deepEqual(await get('/feedback'),[]);
 assert.equal((await post('/feedback',JSON.stringify(feedback))).status,201);
 assert.equal((await get('/feedback')).length,1);
});
