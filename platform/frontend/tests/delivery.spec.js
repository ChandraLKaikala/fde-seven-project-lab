import {test,expect} from '@playwright/test';
const url=process.env.FDE_TEST_URL||'http://127.0.0.1:4173/';
test('connected delivery case creates and verifies seven-project evidence',async({page},testInfo)=>{
 await page.goto(url);
 await expect(page.getByText('7 / 7 modules reachable')).toBeVisible({timeout:30000});
 const requirementMetric=page.getByRole('button',{name:/Requirements \d+ Open module/});
 await expect(requirementMetric).toBeVisible();
 const baseline=Number((await requirementMetric.innerText()).match(/\d+/)[0]);
 await page.getByRole('button',{name:'Start delivery case'}).click();
 await page.getByRole('button',{name:'Run next stage'}).click();
 await expect(page.getByText('1/8 passed',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:new RegExp('Requirements '+(baseline+1)+' Open module')})).toBeVisible();
 await page.getByRole('button',{name:'Run next stage'}).click();
 await expect(page.getByText('2/8 passed',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Approve synthetic invoice'})).toBeVisible();
 await page.reload();
 await expect(page.getByText('2/8 passed',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Approve synthetic invoice'}).click();
 await expect(page.getByText('3/8 passed',{exact:true})).toBeVisible();
 for(let n=4;n<=8;n++){
  await page.getByRole('button',{name:'Run next stage'}).click();
  await expect(page.getByText(n+'/8 passed',{exact:true})).toBeVisible({timeout:30000});
 }
 await expect(page.getByText('All eight checkpoints passed', {exact:false})).toBeVisible();
 await expect(page.getByText('Delivery task completed; original requirement verified',{exact:false}).first()).toBeVisible();
 const completed=await page.evaluate(()=>JSON.parse(sessionStorage.getItem('fde-delivery-case-v5')));
 expect(completed.records.map(r=>r.step)).toEqual([1,2,3,4,5,6,7,8]);
 expect(completed.records[2].evidence.history.some(h=>h.action==='approved')).toBeTruthy();
 expect(completed.records[4].evidence.sources.some(s=>s.id==='finance-02')).toBeTruthy();
 expect(completed.records[6].evidence.reference.passed).toBe(true);
 expect(completed.records[6].evidence.regression.passed).toBe(false);
 expect(completed.records[7].evidence.task.done).toBe(true);
 expect(completed.records[7].evidence.requirement.status).toBe('verified');
 await page.screenshot({path:testInfo.outputPath('delivery-complete.png'),fullPage:true});
 await page.getByRole('button',{name:'01 Discovery'}).click();
 await expect(page.getByText(completed.id+' · Verify office-supply invoice')).toBeVisible();
 await expect(page.getByLabel('Status for '+completed.id+' · Verify office-supply invoice')).toHaveValue('verified');
});
test('retrieval benchmark and paired evaluation report',async({page})=>{
 await page.goto(url);
 await page.getByRole('button',{name:'04 Knowledge'}).click();
 await page.getByRole('button',{name:'Run evidence benchmark'}).click();
 await expect(page.getByText('graph · 3/3 queries',{exact:true})).toBeVisible();
 await expect(page.getByRole('table').first().locator('tbody tr')).toHaveCount(9);
 await expect(page.getByRole('table').first().getByText('Yes',{exact:true})).toHaveCount(9);
 await page.getByRole('button',{name:'06 Evaluations'}).click();
 await page.getByRole('button',{name:'Run evaluation'}).click();
 await expect(page.getByText('reference · structured',{exact:true}).first()).toBeVisible();
 await page.getByLabel('Task mode').selectOption('regression');
 await page.getByRole('button',{name:'Run evaluation'}).click();
 await expect(page.getByRole('heading',{name:'Compare experiments'})).toBeVisible();
 await expect(page.getByText('Matched 5 cases with identical evidence.',{exact:false})).toBeVisible();
 await expect(page.getByText('-20 pp',{exact:true}).first()).toBeVisible();
});
test('forecast renders provider response and discloses unavailable data',async({page})=>{
 test.skip(!!process.env.FDE_TEST_URL,'Browser contract test; travel model is tested separately in real-service smoke');
 await page.goto(url);
 await page.getByRole('button',{name:'05 Agents'}).click();
 await page.getByRole('button',{name:'Run workflow'}).click();
 await expect(page.getByRole('button',{name:'Get 7-day forecast'})).toBeVisible();
 // Stub the provider only for deterministic UI contract coverage; no live forecast asserted.
 await page.route('https://api.open-meteo.com/v1/forecast?**',route=>route.fulfill({json:{timezone:'Europe/Lisbon',daily:{time:['2026-12-15'],temperature_2m_min:[8],temperature_2m_max:[16],precipitation_probability_max:[25]}}}));
 await page.getByRole('button',{name:'Get 7-day forecast'}).click();
 await expect(page.getByText('8 / 16 °C')).toBeVisible();
 await page.unroute('https://api.open-meteo.com/v1/forecast?**');
 await page.route('https://api.open-meteo.com/v1/forecast?**',route=>route.abort());
 await page.getByRole('button',{name:'Get 7-day forecast'}).click();
 await expect(page.getByRole('alert')).toContainText('Live forecast unavailable');
 await expect(page.getByText('8 / 16 °C')).toHaveCount(0);
});

test('review reason survives delayed audit history',async({page})=>{
  test.skip(!process.env.FDE_TEST_URL,'HTTP API contract for the gateway build');
  const review={id:31,status:'pending',revision:0,type:'invoice',vendor:'Synthetic supplier',
    document_number:'SYN-031',currency:'EUR',date:'2026-03-01',net:'10',vat:'2',total:'12',
    description:'Office supplies',gl_account:'6300',errors:[]};
  await page.route('**/api/review/reviews',route=>route.fulfill({json:[review]}));
  let release;
  const history=new Promise(resolve=>{release=resolve});
  await page.route('**/api/review/reviews/31/history',async route=>{
    await history;
    await route.fulfill({json:[{id:1,action:'corrected',reason:'Prior review'}]});
  });
  await page.goto(url+'#review');
  await page.getByRole('button',{name:/SYN-031/}).click();
  const reason=page.getByLabel('Decision or correction reason');
  try {
    await reason.fill('Verified after correction');
    await expect(reason).toHaveValue('Verified after correction');
  } finally {release()}
  await expect(page.getByText('Prior review',{exact:true})).toBeVisible();
  await expect(reason).toHaveValue('Verified after correction');
  await expect(page.getByRole('button',{name:'approved',exact:true})).toBeEnabled();
});
