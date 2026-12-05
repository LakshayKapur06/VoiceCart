import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

async function enableScriptedSpeech(page){
 await page.route('**/capabilities',async route=>{
  const response=await route.fetch();
  await route.fulfill({response,json:{...await response.json(),speech_input:true}});
 });
}

async function scriptedCapture(page){
 await enableScriptedSpeech(page);
 await page.addInitScript(()=>{
  navigator.mediaDevices.getUserMedia=async()=>({getTracks:()=>[{stop(){}}]});
  window.AudioContext=class {
   constructor(){this.sampleRate=16000;this.destination={};}
   createMediaStreamSource(){return {connect(){},disconnect(){}};}
   createScriptProcessor(){const p={connect(){p.timer=setInterval(()=>p.onaudioprocess?.({inputBuffer:{getChannelData:()=>new Float32Array(4096)}}),20);},disconnect(){clearInterval(p.timer);}};return p;}
   async close(){}
  };
 });
}

test('permission denial retains text recovery and focus returns from details',async({page})=>{
 await enableScriptedSpeech(page);
 await page.addInitScript(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Scripted denied','NotAllowedError');};});
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 await page.getByRole('button',{name:'Use VoiceCart'}).click();
 await page.getByRole('button',{name:'Start voice input',exact:true}).click();
 await expect(page.locator('#record-state')).toContainText('Use text input');
 await expect(page.getByLabel('Type a request')).toBeFocused();
 await page.getByRole('button',{name:'Close VoiceCart'}).click();
 await page.getByLabel('Product, category or purpose').fill('backpack');await page.getByRole('button',{name:'Find products'}).click();
 const opener=page.locator('.card').first().getByRole('button',{name:'Product details'});
 await opener.click();await page.keyboard.press('Escape');await expect(opener).toBeFocused();
 await page.setViewportSize({width:320,height:720});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
 expect((await new AxeBuilder({page}).analyze()).violations).toEqual([]);
});

test('corrected transcript is the submitted text and speech failure preserves results',async({page})=>{
 await scriptedCapture(page);
 await page.addInitScript(()=>{
  window.playbackStarts=0;
  HTMLMediaElement.prototype.play=async ()=>{window.playbackStarts++;};
 });
 const drafts=[];
 let submitted=0;
 page.on('request',request=>{if(request.url().endsWith('/query')) submitted++;});
 await page.route('**/transcript/speak',route=>{
  drafts.push(route.request().postDataJSON().text);
  return route.fulfill({body:Buffer.from('scripted media'),contentType:'audio/wav'});
 });
 await page.route('**/transcribe',route=>route.fulfill({json:{text:'Find backpacks under 2,500 rubies.',requires_review:true,cart_mutated:false}}));
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 await page.getByRole('button',{name:'Use VoiceCart'}).click();
 await page.getByRole('button',{name:'Start voice input',exact:true}).click();await expect(page.getByRole('button',{name:'End voice input'})).toBeVisible();await page.waitForTimeout(150);await page.getByRole('button',{name:'End voice input'}).click();
 const transcript=page.getByLabel('Correct the words before submitting');
 await expect(transcript).toBeFocused();
 await expect.poll(()=>page.evaluate(()=>window.playbackStarts)).toBe(1);
 expect(drafts).toEqual(['Find backpacks under 2,500 rubies.']);
 await page.getByRole('button',{name:'Change rubies to rupees'}).click();
 await expect(transcript).toHaveValue('Find backpacks under 2,500 rupees.');
 await expect(transcript).toBeFocused();
 expect(submitted).toBe(0);
 await transcript.fill('blue shirt');
 await page.getByRole('button',{name:'Read transcript aloud'}).click();
 await expect.poll(()=>page.evaluate(()=>window.playbackStarts)).toBe(2);
 expect(drafts).toEqual(['Find backpacks under 2,500 rubies.','blue shirt']);
 expect(submitted).toBe(0);
 const request=page.waitForRequest(r=>r.url().endsWith('/query')&&r.method()==='POST');
 await page.getByRole('button',{name:'Submit transcript'}).click();
 expect((await request).postDataJSON().text).toBe('blue shirt');await expect(page.locator('#review')).toBeHidden();
 await expect(page.locator('#assistant-status')).toContainText('Please clarify');
 await expect(page.locator('#pending')).toBeHidden();
 await expect(page.locator('#cart-count')).toHaveText('0');
 await page.route('**/speak',route=>route.fulfill({status:503,json:{error:'TEST speaker synthesis unavailable; use text.'}}));
 await page.getByLabel('Speak responses').check();
 await page.getByRole('button',{name:'Close VoiceCart'}).click();
 await page.getByLabel('Product, category or purpose').fill('backpack');
 const search = page.waitForResponse(response => response.url().endsWith('/search') && response.ok());
 await page.getByRole('button',{name:'Find products'}).click();
 await search;
 await expect(page.getByRole('alert')).toContainText('use text');await expect(page.getByRole('status')).toContainText('Found');
});

test('expired capability and unavailable interpreter show recovery without cart success',async({page})=>{
 await page.goto('/');await expect(page.getByRole('status')).toContainText('Found');
 await page.route('**/turns',route=>route.fulfill({status:403,json:{error:'TEST session expired; start a new session.'}}));
 await page.getByRole('button',{name:'Find products'}).click();await expect(page.getByRole('alert')).toContainText('session expired');
 await page.unroute('**/turns');
 await page.route('**/query',route=>route.fulfill({status:503,json:{error:'TEST inference timeout; use structured controls.'}}));
 await page.getByRole('button',{name:'Use VoiceCart'}).click();await page.getByLabel('Type a request').fill('add backpack');await page.getByRole('button',{name:'Send request'}).click();
 await expect(page.locator('#assistant-status')).toContainText('inference timeout');await expect(page.locator('#cart-count')).toHaveText('0');
});

test('keyboard-only voice search, list review, explicit add and verified cart playback', async ({page}) => {
 await scriptedCapture(page);
 await page.addInitScript(() => {
  window.playbackStarts = 0;
  HTMLMediaElement.prototype.play = async () => { window.playbackStarts++; };
 });
 await page.route('**/transcribe', route => route.fulfill({json:{text:'find backpack',requires_review:true,cart_mutated:false}}));
 const played = [];
 const wav = Buffer.alloc(44 + 32000);
 wav.write('RIFF', 0); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
 wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
 wav.writeUInt32LE(16000, 24); wav.writeUInt32LE(32000, 28);
 wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34);
 wav.write('data', 36); wav.writeUInt32LE(wav.length - 44, 40);
 await page.route('**/*/speak', route => {
  played.push(new URL(route.request().url()).pathname);
  return route.fulfill({body:wav,contentType:'audio/wav'});
 });
 await page.goto('/');
 await expect(page.getByRole('status')).toContainText('Found');
 await page.keyboard.press('Alt+v');
 const voice = page.getByRole('dialog',{name:'Ask VoiceCart'});
 await expect(voice.getByRole('button',{name:'Start voice input'})).toBeFocused();
 await page.keyboard.press('Alt+h');
 await expect(page.getByRole('dialog',{name:'Shopping help'})).toBeVisible();
 await page.keyboard.press('Alt+h');
 await expect(voice.getByRole('button',{name:'Start voice input'})).toBeFocused();
 await page.keyboard.press('Alt+s');
 await expect(voice.getByRole('button',{name:'End voice input'})).toBeVisible();
 await page.waitForTimeout(120);
 await page.keyboard.press('Alt+s');
 const draft=voice.getByLabel('Correct the words before submitting');
 await expect(draft).toBeFocused();
 await expect.poll(() => page.evaluate(() => window.playbackStarts)).toBe(1);
 await page.keyboard.press('Alt+r');
 await expect.poll(() => page.evaluate(() => window.playbackStarts)).toBe(2);
 await expect(page.locator('#cart-count')).toHaveText('0');
 await page.keyboard.press('Control+Enter');
 await expect(voice).toBeHidden();
 await expect(page.getByRole('button',{name:'Confirm list'})).toBeEnabled();
 await page.keyboard.press('Alt+r');
 await expect.poll(() => page.evaluate(() => window.playbackStarts)).toBe(3);
 await expect(page.getByRole('button',{name:'Confirm list'})).toBeEnabled();
 const ack=page.waitForResponse(response=>response.url().endsWith('/ack'));
 await page.keyboard.press('Alt+l');
 expect(await (await ack).json()).toEqual({acknowledged:true});
 await expect(page.locator('#list-review-status')).toContainText('List confirmed');
 await page.keyboard.press('Alt+1');
 await expect(page.locator('.card').first().getByRole('button',{name:'Add to local cart'})).toBeFocused();
 await expect(page.locator('#cart-count')).toHaveText('0');
 await page.keyboard.press('Enter');
 await expect(page.locator('#cart-count')).toHaveText('1');
 await page.keyboard.press('Alt+c');
 const cart=page.getByRole('dialog',{name:'Your local cart'});
 await expect(cart.getByRole('button',{name:'Read cart aloud'})).toBeFocused();
 await page.keyboard.press('Alt+r');
 await expect.poll(() => page.evaluate(() => window.playbackStarts)).toBe(4);
 expect(played).toEqual(['/api/local/transcript/speak','/api/local/transcript/speak','/api/local/results/speak','/api/local/cart/speak']);
 await expect(cart.getByRole('spinbutton')).toHaveValue('1');
 await page.keyboard.press('Escape');
 await expect(cart).toBeVisible();
 await expect(cart.getByRole('button',{name:'Stop playback'})).toBeHidden();
 await page.keyboard.press('Escape');
 await expect(cart).toBeHidden();
});

test('a delayed list confirmation and a quick numbered add keep the same list', async ({page}) => {
 await page.goto('/');
 const launch = page.getByRole('button',{name:'Use VoiceCart'});
 const voice = page.getByRole('dialog',{name:'Ask VoiceCart'});
 const input = voice.getByLabel('Type a request');
 const send = voice.getByRole('button',{name:'Send request'});
 await launch.click();
 await input.fill('find backpack');
 const searched = page.waitForResponse(response => response.url().endsWith('/query'));
 await send.click();
 const list = (await (await searched).json()).listing;
 await expect(voice).toBeHidden();

 let release, reached;
 const hold = new Promise(resolve => {release = resolve;});
 const arrived = new Promise(resolve => {reached = resolve;});
 await page.route('**/ack',async route => {
  reached();
  await hold;
  await route.continue();
 },{times:1});
 await page.getByRole('button',{name:'Confirm list'}).click();
 await arrived;
 try {
  await expect(page.locator('#list-review-status')).toHaveText('Confirming the result list…');
  await expect(page.locator('#results button[data-mutation]').first()).toBeDisabled();
  await launch.click();
  await input.fill('Add the second product to the cart.');
  await expect(send).toBeDisabled();
  await page.keyboard.press('Control+Enter');
  await expect(voice).toContainText('Confirming the result list');
  const ack = page.waitForResponse(response => response.url().endsWith('/ack'));
  release();
  expect((await (await ack).json()).acknowledged).toBe(true);
  await expect(voice).toContainText('List confirmed');
  await expect(send).toBeEnabled();
  await page.keyboard.press('Escape');
  await expect(voice).toBeHidden();
  await page.getByRole('button',{name:'Continue with VoiceCart'}).click();
  await expect(input).toHaveValue('Add the second product to the cart.');
  const added = page.waitForResponse(response => response.url().endsWith('/query'));
  await send.click();
  expect((await (await added).json()).receipt?.variant_id).toBe(list.offers[1].variant_id);
  await expect(page.locator('#cart-count')).toHaveText('1');
 } finally {
  release();
 }
});

test('reviewed voice commands add the first and second products from the confirmed order', async ({page}) => {
 await scriptedCapture(page);
 let transcript = '';
 await page.route('**/transcribe', route => route.fulfill({json:{
  text:transcript, requires_review:true, cart_mutated:false
 }}));
 await page.goto('/');
 await expect(page.getByRole('status')).toContainText('Found');
 const voice = page.getByRole('dialog',{name:'Ask VoiceCart'});
 async function say(text) {
  transcript = text;
  await page.keyboard.press('Alt+s');
  await expect(voice.getByRole('button',{name:'End voice input'})).toBeVisible();
  await page.waitForTimeout(120);
  await page.keyboard.press('Alt+s');
  await expect(voice.getByLabel('Correct the words before submitting')).toHaveValue(text);
  const reply = page.waitForResponse(response=>response.url().endsWith('/query'));
  await page.keyboard.press('Control+Enter');
  return (await reply).json();
 }
 const search = await say('find backpack');
 await expect(voice).toBeHidden();
 await page.keyboard.press('Alt+l');
 await expect(page.locator('#list-review-status')).toContainText('List confirmed');
 const continueButton = page.getByRole('button',{name:'Continue with VoiceCart'});
 await expect(continueButton).toBeFocused();
 await continueButton.click();
 await expect(voice).toBeVisible();
 let releaseHistory, historyRequested;
 const holdHistory = new Promise(resolve => {releaseHistory = resolve;});
 const historyReached = new Promise(resolve => {historyRequested = resolve;});
 await page.route('**/operations', async route => {
  historyRequested();
  await holdHistory;
  await route.continue();
 }, {times:1});
 try {
  const second = await say('Add the second product to the cart.');
  expect(second.receipt?.variant_id).toBe(search.listing.offers[1].variant_id);
  await historyReached;
  await expect(page.locator('#cart-count')).toHaveText('1');
  const first = await say('Add the first product to the cart.');
  expect(first.receipt?.variant_id).toBe(search.listing.offers[0].variant_id);
  await expect(page.locator('#cart-count')).toHaveText('2');
  await expect(voice.getByRole('button',{name:'Stop and check request'})).toBeHidden();
 } finally {
  releaseHistory();
 }
});
