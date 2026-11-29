import {test} from 'node:test';import assert from 'node:assert/strict';import {VoiceCartMerchantClient} from './voicecart.mjs';
const options={baseUrl:process.env.VOICECART_BROWSER_URL||'http://127.0.0.1:8089',adminToken:'TEST-ONLY-ADMIN-KEY-DO-NOT-USE-OUTSIDE-TESTS'};
test('integration credential can search but cannot publish a catalogue',async()=>{
 const token='TEST-ONLY-INTEGRATION-KEY-DO-NOT-USE-OUTSIDE-TESTS';
 const client=new VoiceCartMerchantClient({baseUrl:options.baseUrl,integrationToken:token});
 assert.ok((await client.search('backpack',{currency:'INR'})).items.length);
 assert.throws(()=>client.synchronize({}));
 const denied=await fetch(options.baseUrl+'/api/local/admin/import',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:'{}'});
 assert.equal(denied.status,403);
});
test('transport failure retains the original operation and never retries',async()=>{
 let calls=0;const client=new VoiceCartMerchantClient({...options,fetch:async()=>{calls++;throw new Error('TEST lost response');}});
 await assert.rejects(client.addToCart('TEST-session',{operation_id:'TEST-original'}),error=>error.operationId==='TEST-original'&&error.outcome==='unknown');
 assert.equal(calls,1);
});
test('oversized SDK response is bounded and not a success',async()=>{
 const client=new VoiceCartMerchantClient({...options,fetch:async()=>new Response('x'.repeat(4*1024*1024+1))});
 await assert.rejects(client.search('backpack'),error=>error.outcome==='unknown');
});
test('SDK rejects insecure external origins and missing identities',()=>{assert.throws(()=>new VoiceCartMerchantClient({...options,baseUrl:'http://untrusted.invalid'}));assert.throws(()=>new VoiceCartMerchantClient({...options,merchant:'../other'}));const client=new VoiceCartMerchantClient(options);assert.throws(()=>client.addToCart('session',{}));});
test('SDK actual local merchant session/search/add/replay/receipt/quantity/remove',async()=>{const client=new VoiceCartMerchantClient(options);const {session_id:session}=await client.createSession();const result=await client.search('college backpack',{currency:'INR'});assert.ok(result.items.length);const item=result.items[0];const intent={operation_id:crypto.randomUUID(),variant_id:item.variant_id,quantity:1,currency:'INR',revision:item.revision,unit_price_minor:item.price_minor};const first=await client.addToCart(session,intent);const replay=await client.addToCart(session,intent);assert.equal(first.receipt.operation_id,replay.receipt.operation_id);assert.equal((await client.cart(session)).items[0].quantity,1);assert.equal((await client.operation(session,intent.operation_id)).status,'committed');assert.equal((await client.refreshOffers([item.variant_id])).offers.length,1);assert.equal((await client.lookup(item.product_id)).product.product_id,item.product_id);await client.setQuantity(session,{operation_id:crypto.randomUUID(),variant_id:item.variant_id,quantity:0,currency:'INR'});assert.equal((await client.cart(session)).items.length,0);});
