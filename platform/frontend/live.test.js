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

import {extract, checks, queue} from './src/invoice.js';
const sample = 'INVOICE\nVendor: Café Goods\nInvoice number: A-001\nDate: 2026-01-10\nCurrency: EUR\nNet: 10\nVAT: 2\nTotal: 12.00\nDescription: Office stationery';

test('invoice evidence must agree across repeated fields, aliases, kinds and GL mappings',()=>{
  assert.deepEqual(checks(extract(sample+'\nTotaal: 12,00'),[]).errors,[]);
  for (const line of ['Total: 120','Gesamt: 25','Supplier: Other','Receipt number: 12','RECEIPT'])
    assert.ok(checks(extract(sample+'\n'+line),[]).errors.length);
  assert.equal(checks(extract(sample+' and travel'),[]).gl_account,null);
  assert.ok(checks(extract(sample.replace('2026-','0000-')),[]).errors.length);
});

test('active conflicts are symmetric, exclude rejected rows and preserve punctuation',()=>{
  const a = {...extract(sample),id:1,status:'pending'};
  const b = {...a,id:2,vendor:'CAFE\u0301   GOODS',document_number:'a-001'};
  assert.ok(queue([a,b]).every(row=>row.errors.includes('Possible duplicate')));
  assert.deepEqual(checks(a,[a,{...b,status:'rejected'}]).errors,[]);
  assert.deepEqual(checks(a,[a,{...b,document_number:'A001'}]).errors,[]);
  assert.deepEqual(checks(a,[a,{...b,document_number:'A-1'}]).errors,[]);
  assert.ok(checks(b,[{...a,status:'approved'}]).errors.includes('Possible duplicate'));
});

test('localized number labels identify the kind and expose conflicting headings',()=>{
  for (const [label,kind,other] of [
    ['Factuurnummer','invoice','BON'],['Rechnungsnummer','invoice','QUITTUNG'],
    ['Nume\u0301ro de facture','invoice','REÇU'],['Numéro de reçu','receipt','FACTURE'],
    ['Bonnummer','receipt','FACTUUR']
  ]) {
    const text=label+': 44';
    assert.equal(extract(text).type,kind);
    assert.equal(extract(text).document_number,'44');
    assert.equal(extract(other+'\n'+text).type,'unknown');
  }
});

test('price and reissue text cannot authorize travel coding',()=>{
  for (const [description,account] of [
    ['Preis',null],['Reissue',null],['Officer',null],['Bürobedarf Preis','6300'],
    ['Reisekosten','6400'],['Reiskosten','6400'],['Re\u0301paration','6200'],
    ['Kantoorartikelen','6300'],['Office / travel',null]
  ]) {
    const result=checks({...extract(sample),description},[]);
    assert.equal(result.gl_account,account,description);
    assert.equal(result.errors.length>0,account===null,description);
  }
});
