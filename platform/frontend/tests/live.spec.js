import {test,expect} from '@playwright/test';
test('overview tracks other tabs without reloading or losing a delivery case',async({context,page})=>{
  const url=process.env.FDE_TEST_URL||'http://127.0.0.1:4173/';
  await page.goto(url);
  const metric=page.locator('.activity-metric').filter({hasText:'Open tasks'}).locator('strong');
  await expect(metric).toHaveText(/^\d+$/);
  const initial=Number(await metric.innerText());
  await page.getByRole('button',{name:'Start delivery case'}).click();
  const other=await context.newPage();
  await other.goto(url+'#deployment');
  const title='Live task '+Date.now();
  await other.getByLabel('New task').fill(title);
  await other.getByRole('button',{name:'Add task'}).click();
  const task=other.locator('.record').filter({hasText:title});
  await expect(task).toBeVisible();
  await expect(metric).toHaveText(String(initial+1),{timeout:18000});
  await task.getByRole('button',{name:'Complete',exact:true}).click();
  await expect(metric).toHaveText(String(initial),{timeout:18000});
  await expect(page.getByRole('button',{name:'Run next stage'})).toBeVisible();
});

test('slow browser evaluation cannot overwrite newer workspace data',async({page})=>{
  test.skip(!!process.env.FDE_TEST_URL,'Browser-local storage only');
  await page.goto('http://127.0.0.1:4173/#eval');
  // Simulate another writer while the request is in flight. No real GitHub traffic.
  await page.route('https://api.github.com/repos/example/sample/**',async route=>{
    if(route.request().url().endsWith('/releases/latest')){
      await page.evaluate(()=>localStorage.setItem('fde-workbench-v1',JSON.stringify({tasks:[{id:'1',title:'Keep me',done:false}]})));
      return route.fulfill({status:404,json:{}});
    }
    return route.fulfill({json:[{sha:'123456789abc',commit:{message:'fix: test'}}]});
  });
  await page.getByLabel('Public GitHub repository').fill('example/sample');
  await page.getByRole('button',{name:'Run evaluation'}).click();
  await expect(page.getByRole('alert')).toContainText('Workspace changed');
  const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('fde-workbench-v1')));
  expect(saved.tasks[0].title).toBe('Keep me');
  expect(saved.runs).toBeUndefined();
});

test('experiment export contains only numeric case evidence',async({page})=>{
  const url=process.env.FDE_TEST_URL||'http://127.0.0.1:4173/';
  await page.goto(url+'#eval');
  await page.getByRole('button',{name:'Run evaluation'}).click();
  const downloadPromise=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download numeric scores'}).click();
  const download=await downloadPromise;
  const stream=await download.createReadStream();
  let body='';
  for await(const chunk of stream)body+=chunk;
  const scores={accuracy:1, completeness:1, formatting:1};
  expect(JSON.parse(body)).toEqual({cases:5,averages:scores,results:[1,2,3,4,5].map(id=>({id,scores}))});
});

test('uploaded source preview stays bound to its own invoice',async({page})=>{
  const url=process.env.FDE_TEST_URL||'http://127.0.0.1:4173/';
  await page.goto(url+'#review');
  await page.getByLabel('Upload document').setInputFiles({
    name:'first.txt',mimeType:'text/plain',
    buffer:Buffer.from('INVOICE\nVendor: First supplier\nInvoice number: UPLOAD-01')
  });
  const preview=page.getByText('Selected source · first.txt');
  await expect(preview).toBeVisible();
  await page.getByLabel('Invoice / receipt text').fill('INVOICE\nVendor: Second supplier\nInvoice number: PASTE-02');
  await page.getByRole('button',{name:'Extract & validate'}).click();
  await expect(page.getByLabel('vendor',{exact:true})).toHaveValue('Second supplier');
  await expect(preview).toHaveCount(0);
  await page.getByRole('button',{name:/First supplier/}).first().click();
  await expect(preview).toBeVisible();
});

test('second tab cannot overwrite an active writer or approve a stale revision',async({page,context})=>{
  test.skip(!!process.env.FDE_TEST_URL,'Browser-local storage contract');
  const url='http://127.0.0.1:4173/#review';
  await page.goto(url);
  await page.getByRole('button',{name:'Extract & validate'}).click();
  await expect(page.getByLabel('vendor',{exact:true})).toHaveValue(/.+/);
  const other=await context.newPage();
  await other.goto(url);
  await other.getByRole('button',{name:/INV-2026/}).first().click();
  const reason=other.getByLabel('Decision or correction reason');
  await reason.fill('Verified original invoice');
  const approve=other.getByRole('button',{name:'approved',exact:true});
  await expect(reason).toHaveValue('Verified original invoice');
  await expect(approve).toBeEnabled();
  const held=()=>other.evaluate(async()=>{
    const snapshot=await navigator.locks.query();
    return snapshot.held.filter(lock=>lock.name==='fde-workbench-v1'&&lock.mode==='exclusive').length;
  });
  await test.step('reject the second writer while the first tab owns the origin lock',async()=>{
    await page.bringToFront();
    // Retain the actual request until it settles. Report rejection instead
    // of leaving an unrelated readiness promise pending until test timeout.
    await page.evaluate(()=>{
      const gate=new Promise(resolve=>{window.finishWrite=resolve});
      window.writer=navigator.locks.request('fde-workbench-v1',()=>gate);
    });
    try {
      await expect.poll(held,{message:'first tab owns the exclusive workspace lock'}).toBe(1);
      await other.bringToFront();
      await approve.click();
      await expect(other.getByRole('alert')).toContainText('Workspace busy');
      const blocked=await other.evaluate(()=>JSON.parse(localStorage.getItem('fde-workbench-v1')));
      expect(blocked.reviews[0]).toMatchObject({revision:0,status:'pending'});
      expect(blocked.history??[]).toEqual([]);
    } finally {
      await page.bringToFront();
      await page.evaluate(async()=>{
        window.finishWrite();
        await window.writer;
        delete window.writer;
        delete window.finishWrite;
      });
    }
    await expect.poll(held,{message:'origin lock released before correcting'}).toBe(0);
  },{timeout:20000});
  await page.getByLabel('vendor',{exact:true}).fill('Updated supplier');
  await page.getByLabel('Decision or correction reason').fill('Source corrected');
  const save=page.getByRole('button',{name:'Save corrections'});
  await expect(save).toBeEnabled();
  await save.click();
  await expect(page.getByText('corrected',{exact:true})).toBeVisible();
  await other.bringToFront();
  await expect(other.getByLabel('vendor',{exact:true})).toHaveValue('Tulip Office Supplies');
  await expect(reason).toHaveValue('Verified original invoice');
  await expect(approve).toBeEnabled();
  await approve.click();
  await expect(other.getByRole('alert')).toContainText('Review changed');
  const state=await other.evaluate(()=>JSON.parse(localStorage.getItem('fde-workbench-v1')));
  expect(state.reviews[0]).toMatchObject({vendor:'Updated supplier',revision:1,status:'pending'});
  expect(state.history.map(event=>event.action)).toEqual(['corrected']);
});
