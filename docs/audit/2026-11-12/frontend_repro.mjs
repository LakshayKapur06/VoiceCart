/** Audit harness: real function source, stubbed network/DOM, no commerce writes. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync('voicecart/web/app.js','utf8');
const mutate=source.slice(source.indexOf('async function mutate('),source.indexOf('function showDetails('));
const calls=[];
const context={busy:false,pending:null,pendingView(){},clearError(){},announce(){},error(){},
  async refreshCart(){},async api(resource,body){calls.push({resource,...body});if(calls.length===1)throw new Error('AUDIT: simulated lost reply after commit');return {code:'added',text:'AUDIT stub only'};}};
vm.createContext(context);
vm.runInContext(mutate,context);
await vm.runInContext("mutate('cart/add',{operation_id:'audit-original'})",context);
assert.equal(context.pending.body.operation_id,'audit-original');
await vm.runInContext("mutate('cart/add',{operation_id:'audit-replacement'})",context);
assert.equal(calls.length,2);
assert.equal(calls[1].operation_id,'audit-replacement');
assert.equal(context.pending,null);
console.log(JSON.stringify({finding:'VC-01',status:'reproduced',network:'stubbed; no backend or cart writes',observed:'A second operation with a new identity was dispatched and cleared the original pending record',calls},null,2));
