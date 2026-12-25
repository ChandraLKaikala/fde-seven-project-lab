import {test} from 'node:test';
import assert from 'node:assert/strict';
import {subscribe,activity} from './src/live.js';

test('aggregate failure leaves healthy counters and zero intact',async()=>{
  const responses = [{count:0},new Error('offline'),{count:2},{count:-1}];
  const result=await activity(async(path, options)=>{
    assert.equal(options.cache,'no-store');
    assert.match(path,/\/activity$/);
    const response=responses.shift();
    if(response instanceof Error)throw response;
    return response;
  });
  assert.deepEqual(result.map(m=>m.value),[0,'—',2,'—']);
});

test('superseded reads cannot replace fresh counts, hidden tabs pause, cleanup removes listeners',async()=>{
  const page = new EventTarget(), events = new EventTarget();
  const pending = [], results = [];
  const read=signal=>new Promise(resolve=>pending.push({signal,resolve}));
  const stop=subscribe({page,events,read,publish:r=>results.push(r),storageKey:'store'});
  const change=key=>events.dispatchEvent(Object.assign(new Event('storage'),{key}));
  change('theme');
  assert.equal(pending.length,1);
  change('store');
  assert.equal(pending[0].signal.aborted,true);
  pending[1].resolve(2);
  pending[0].resolve(1);
  await Promise.resolve();
  assert.deepEqual(results,[2]);
  page.hidden=true;
  page.dispatchEvent(new Event('visibilitychange'));
  change(null);
  assert.equal(pending.length,2);
  page.hidden=false;
  page.dispatchEvent(new Event('visibilitychange'));
  assert.equal(pending.length,3);
  stop();
  assert.equal(pending[2].signal.aborted,true);
  change('store');
  page.dispatchEvent(new Event('visibilitychange'));
  assert.equal(pending.length,3);
});

test('Docker polling waits for the previous request and stops after cleanup',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const page=new EventTarget();
  const pending=[];
  const stop=subscribe({page,events:page,interval:10000,
    read:()=>new Promise(resolve=>pending.push(resolve)),publish:()=>{}});
  t.mock.timers.tick(50000);
  assert.equal(pending.length,1);
  pending[0]();
  await Promise.resolve();
  t.mock.timers.tick(10000);
  assert.equal(pending.length,2);
  stop();
  pending[1]();
  await Promise.resolve();
  t.mock.timers.tick(50000);
  assert.equal(pending.length,2);
});

import {amountError,nextRevision} from './src/invoice.js';

test('invoice arithmetic compares exact cents through the 16-digit limit',()=>{
  assert.equal(amountError({net:'80000000000000.01',vat:'0',total:'80000000000000.02'}),'Net + VAT does not equal total');
  assert.equal(amountError({net:'9999999999999999.9',vat:'0.09',total:'9999999999999999.99'}),null);
  for (const value of ['1e8','1.234','-1','10000000000000000',null,1])
    assert.equal(amountError({net:value,vat:'0',total:value}),'Invalid decimal amounts');
});

test('legacy reviews start at revision zero and stale edits fail',()=>{
  assert.equal(nextRevision({},{}),1);
  assert.equal(nextRevision({revision:1},{revision:1}),2);
  for (const revision of [0,undefined,null,'1',true])
    assert.throws(()=>nextRevision({revision:1},{revision}),/Review changed/);
});
