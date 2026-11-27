/** Render audit using real shipped assets and explicitly fabricated API fixtures.
 * No production server, merchant, speech provider or database is contacted.
 */
import {chromium} from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import fs from 'node:fs/promises';

const out='docs/audit/2026-11-12';
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const context=await browser.newContext();
const page=await context.newPage();
const errors=[];page.on('pageerror',e=>errors.push(e.message));
const item={product_id:'AUDIT-FIXTURE',variant_id:'AUDIT-FIXTURE-VARIANT',name:'AUDIT FIXTURE — College backpack',currency:'INR',price_minor:150000,price_freshness:'current',available:true,stock_quantity:8,colour:'black',size:'medium',metadata:{brand:'FABRICATED AUDIT DATA',attributes:{Purpose:'Layout verification only'}},can_add:true,historical:false,revision:'audit-fixture'};
let mode='normal';
await page.route('**/*',async route=>{
 const path=new URL(route.request().url()).pathname;
 if(path.startsWith('/api/')){
  let payload={};
  if(path.endsWith('/sessions'))payload={session_id:'AUDIT-ONLY',currency:'INR',merchant:'local'};
  else if(path.endsWith('/cart'))payload={items:[],subtotals_minor:{},totals_complete:true,scope:'FABRICATED AUDIT FIXTURE; no database'};
  else if(path.endsWith('/operations'))payload={operations:[]};
  else if(path.endsWith('/turns'))payload={turn_id:'AUDIT-TURN'};
  else if(path.endsWith('/search'))payload={items:[item],total:1,coverage:'AUDIT FIXTURE',message:'Found 1 FABRICATED AUDIT FIXTURE; layout only.',cheapest:null};
  else if(path.endsWith('/query')){
   if(mode==='unknown')payload={code:'outcome_unknown',text:'AUDIT: uncertain operation',operation_id:'audit-op'};
   else payload={code:'results',text:'AUDIT: verified result listing',listing:{list_id:'audit-list',turn_id:'AUDIT-TURN',offers:[{variant_id:item.variant_id,product_name:item.name,unit_price_minor:item.price_minor,currency:'INR',catalogue_revision:'audit-fixture',colour:'black',size:'medium'}]}};
  }
  else if(path.endsWith('/transcribe'))payload={text:'AUDIT FIXTURE transcript',requires_review:true,cart_mutated:false};
  else if(path.endsWith('/cancel'))payload={code:'cancelled'};
  else if(path.endsWith('/admin/export'))payload={snapshot:{products:[],variants:[],source:'AUDIT FIXTURE',valid_until:'2099-01-01T00:00:00Z'}};
  else if(path.endsWith('/admin/analytics'))payload={environment:'test',coverage:{variants:0,priced:0},committed_local_adds:0,events:[]};
  else if(path.endsWith('/admin/imports'))payload={imports:[]};
  else if(path.endsWith('/admin/catalogue'))payload={items:[],total:0,revision:'audit-fixture',coverage:'AUDIT FIXTURE'};
  return route.fulfill({json:payload});
 }
 const name={'/':'index.html','/admin':'admin.html','/app.js':'app.js','/admin.js':'admin.js','/style.css':'style.css'}[path];
 if(!name)return route.abort();
 return route.fulfill({body:await fs.readFile('voicecart/web/'+name),contentType:name.endsWith('.html')?'text/html':name.endsWith('.css')?'text/css':'text/javascript'});
});
const observations=[];
try{
 await page.goto('http://127.0.0.1:8089/');await page.locator('.card').waitFor();
 for(const [name,width,height]of [['desktop',1440,1000],['tablet',768,1024],['mobile',320,800]]){
  await page.setViewportSize({width,height});
  await page.screenshot({path:`${out}/${name}.png`,fullPage:true});
  observations.push({state:name,width,overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),violations:(await new AxeBuilder({page}).analyze()).violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.length}))});
 }
 await page.setViewportSize({width:1440,height:1000});
 await page.locator('#assistant-mode').check();await page.locator('#query').fill('AUDIT fixture');await page.locator('#search-form').evaluate(e=>e.requestSubmit());
 await page.locator('#ack-list').waitFor({state:'visible'});
 await page.screenshot({path:`${out}/assistant.png`,fullPage:true});
 observations.push({state:'assistant list',ackVisible:await page.locator('#ack-list').isVisible()});
 mode='unknown';await page.locator('#search-form').evaluate(e=>e.requestSubmit());await page.locator('#pending').waitFor({state:'visible'});
 observations.push({state:'assistant uncertainty after list',staleAckVisible:await page.locator('#ack-list').isVisible(),summary:await page.locator('#result-summary').textContent()});
 await page.goto('http://127.0.0.1:8089/admin');
 await page.screenshot({path:`${out}/admin-login.png`,fullPage:true});
 observations.push({state:'admin login',violations:(await new AxeBuilder({page}).analyze()).violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.length}))});
 await fs.writeFile(`${out}/FRONTEND.json`,JSON.stringify({scope:'Real HTML/CSS/JS; FABRICATED intercepted API fixtures. No backend, real model, physical audio or merchant verification.',observations,pageErrors:errors},null,2));
 console.log(JSON.stringify({observations,pageErrors:errors},null,2));
}finally{await browser.close();}
