import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('cancel fences a delayed search response from the visible results',async({page})=>{
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 let release,arrived;const requested=new Promise(resolve=>arrived=resolve);
 await page.route('**/search',async route=>{arrived();await new Promise(resolve=>release=resolve);try{await route.fulfill({json:{items:[],total:999,coverage:'STALE',message:'STALE RESULT'}});}catch{}});
 await page.getByRole('button',{name:'Find products'}).click();await requested;
 await expect(page.locator('.card')).toHaveCount(0);
 await expect(page.locator('#results')).toHaveAttribute('aria-busy','true');
 await page.getByRole('button',{name:'Cancel / stop',exact:true}).click();release();
 await expect(page.getByRole('status')).toContainText('Stopped');
 await expect(page.locator('#result-summary')).not.toContainText('999');
 await expect(page.getByRole('status')).not.toContainText('STALE');
});

test('customer search, details, add, quantity, remove and reload recovery',async({page})=>{
 await page.goto('/');
 await expect(page.getByRole('heading',{name:'Products to explore'})).toBeVisible();
 await page.getByLabel('Product, category or purpose').fill('college backpack');
 await page.getByRole('button',{name:'Find products'}).click();
 await expect(page.locator('.card').first()).toBeVisible();
 await page.locator('.card').first().getByRole('button',{name:'Product details'}).click();
 await expect(page.getByRole('dialog')).toBeVisible();
 await page.getByRole('button',{name:'Close details'}).click();
 await page.locator('.card').first().getByRole('button',{name:'Add to local cart'}).click();
 await expect(page.getByRole('status')).toContainText('Added 1');
 await page.getByRole('button',{name:/Your cart/}).click();
 const quantity=page.getByRole('spinbutton',{name:/Quantity for/});
 await quantity.fill('2');await page.getByRole('button',{name:'Update quantity'}).click();
 // The edited input already says 2. Wait for the server outcome before reload.
 await expect(page.locator('#pending')).toBeHidden();
 await expect(page.getByRole('status')).toContainText('committed');
 await expect(quantity).toHaveValue('2');
 await page.getByRole('button',{name:'Close cart'}).click();
 // Hold initialization so cart availability is checked before the session is ready.
 let releaseStartup;
 const startup = new Promise(resolve=>{releaseStartup=resolve;});
 await page.route('**/capabilities',async route=>{await startup;await route.continue();},{times:1});
 const cartButton=page.getByRole('button',{name:/Your cart/});
 try {
  await page.reload();
  await expect(cartButton).toBeDisabled();
 } finally {
  releaseStartup();
 }
 await cartButton.click();await expect(page.getByRole('spinbutton',{name:/Quantity for/})).toHaveValue('2');
 await page.getByRole('button',{name:'Remove',exact:true}).click();
 await expect(page.getByText('Your cart is empty.')).toBeVisible();
});

test('keyboard dialogs, shortcuts, semantic accessibility and responsive layout',async({page})=>{
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 await page.keyboard.press('Alt+h');await expect(page.getByRole('dialog')).toBeVisible();
 await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).not.toBeVisible();
 await page.keyboard.press('Tab');
 const results=await new AxeBuilder({page}).analyze();expect(results.violations).toEqual([]);
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 await page.getByRole('button',{name:'Show filters'}).click();
 await page.getByLabel('Currency').selectOption('USD');await page.getByRole('button',{name:'Find products'}).click();
 await expect(page.getByText('No matching imported records.',{exact:false})).toBeVisible();
});

test('scripted-capture/ASR review and late-transcript cancellation never add',async({page})=>{
 await page.addInitScript(()=>{
  navigator.mediaDevices.getUserMedia=async()=>({getTracks:()=>[{stop(){}}]});
  window.AudioContext=class {
   constructor(){this.sampleRate=48000;this.destination={};}
   createMediaStreamSource(){return {connect(){},disconnect(){}};}
   createScriptProcessor(){const processor={connect(){processor.timer=setInterval(()=>processor.onaudioprocess?.({inputBuffer:{getChannelData:()=>new Float32Array(4096)}}),30);},disconnect(){clearInterval(processor.timer);}};return processor;}
   async close(){}
  };
 });
 await page.route('**/capabilities',async route=>{
  const response=await route.fetch();
  await route.fulfill({response,json:{...await response.json(),speech_input:true}});
 });
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 await page.route('**/transcribe',route=>route.fulfill({json:{text:'college backpack',requires_review:true,cart_mutated:false}}));
 await page.getByRole('button',{name:'Use VoiceCart'}).click();
 await page.getByRole('button',{name:'Start voice input',exact:true}).click();await expect(page.getByRole('button',{name:'End voice input'})).toBeVisible();await page.waitForTimeout(200);
 await page.getByRole('button',{name:'End voice input'}).click();await expect(page.getByLabel('Correct the words before submitting')).toHaveValue('college backpack');
 await expect(page.locator('#cart-count')).toHaveText('0');await page.getByRole('button',{name:'Discard',exact:true}).click();
 await page.unroute('**/transcribe');let release;let arrived;const requested=new Promise(resolve=>arrived=resolve);
 await page.route('**/transcribe',async route=>{arrived();await new Promise(resolve=>release=resolve);try{await route.fulfill({json:{text:'STALE TEST TRANSCRIPT'}});}catch{}});
 await page.getByRole('button',{name:'Start voice input',exact:true}).click();await expect(page.getByRole('button',{name:'End voice input'})).toBeVisible();await page.waitForTimeout(200);await page.getByRole('button',{name:'End voice input'}).click();await requested;
 await page.getByRole('button',{name:'Cancel / stop',exact:true}).click();release();await page.waitForTimeout(200);
 await expect(page.locator('#review')).toBeHidden();await expect(page.locator('#cart-count')).toHaveText('0');
 await page.unroute('**/transcribe');await page.route('**/transcribe',route=>route.fulfill({status:503,json:{error:'TEST ASR unavailable; use text.'}}));
 await page.getByRole('button',{name:'Start voice input',exact:true}).click();await expect(page.getByRole('button',{name:'End voice input'})).toBeVisible();await page.waitForTimeout(200);await page.getByRole('button',{name:'End voice input'}).click();await expect(page.locator('#record-state')).toContainText('TEST ASR unavailable');
});

test('store filters combine before paging and clearing restores the catalogue', async ({page}) => {
 await page.goto('/');
 await expect(page.getByRole('status')).toContainText('Found');
 await page.getByLabel('Department',{exact:true}).selectOption('backpack');
 await page.getByLabel('Colour').fill('Black');
 await page.getByLabel('Size').fill('Medium');
 await page.getByLabel('In stock only').check();
 await page.getByLabel('Minimum price').fill('1000');
 await page.getByLabel('Maximum price').fill('2000');
 await page.getByRole('button',{name:'Apply filters'}).click();
 const cards=page.locator('.card h3');
 await expect(cards).toHaveText(['College backpack']);
 await expect(page.locator('#active-filters')).toContainText('In stock only');
 await expect(page.getByRole('button',{name:'Bags'})).toHaveAttribute('aria-pressed','true');
 await page.getByLabel('Minimum price').clear();
 await page.getByLabel('Sort by').selectOption('price-desc');
 await expect(cards).toHaveText(['College backpack','Backpack']);
 await page.getByRole('button',{name:'Clear filters'}).click();
 await expect(cards).toHaveCount(3);
 await expect(page.locator('#active-filters')).toBeHidden();
});

test('header opens a focused assistant and its new query replaces the storefront list', async ({page}) => {
 await page.goto('/');
 await expect(page.locator('.card h3')).toHaveCount(3);
 const launch=page.getByRole('button',{name:'Use VoiceCart'});
 await launch.focus(); await page.keyboard.press('Enter');
 const dialog=page.getByRole('dialog',{name:'Ask VoiceCart'});
 await expect(dialog).toBeVisible();
 await expect(dialog.getByLabel('Type a request')).toBeFocused();
 expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
 await page.keyboard.press('Escape');
 await expect(launch).toBeFocused();
 await launch.click();
 let release, arrive;
 const arrived=new Promise(resolve=>arrive=resolve);
 await page.route('**/query',async route=>{
  arrive();
  await new Promise(resolve=>release=resolve);
  await route.continue();
 });
 await dialog.getByLabel('Type a request').fill('find backpack');
 await dialog.getByRole('button',{name:'Send request'}).click();
 await arrived;
 await expect(page.locator('.card')).toHaveCount(0);
 await expect(page.locator('#results')).toHaveAttribute('aria-busy','true');
 release();
 await expect(dialog).toBeHidden();
 await expect(page.getByRole('heading',{name:'Products to explore'})).toBeFocused();
 await expect(page.locator('.card')).toHaveCount(2);
});
