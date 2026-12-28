import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {LoopdoseClient,validateContract,contractFingerprint,evaluationFingerprint} from '../index.js';

const v=JSON.parse(readFileSync(new URL('../../task-text-vectors.json',import.meta.url),'utf8'));
const base=v.legacy.contract;
const fixture=(request)=>new Response(JSON.stringify({jsonrpc:'2.0',id:JSON.parse(request.body).id,
  result:{content:[{type:'text',text:'{}'}]}}),{headers:{'content-type':'application/json'}});

test('recorded task text and 2000 Unicode characters reach every client method intact',async()=>{
  const calls=[];
  const c=new LoopdoseClient({fetchImpl:async(_,r)=>{calls.push(JSON.parse(r.body));return fixture(r);}});
  for(const task of [...v.real_queries.map(x=>x.arguments.task),'x'.repeat(2000),'😀'.repeat(2000)]){
    assert.equal(validateContract({...base,task}).task,task);
    await c.chooseTool({task});await c.checkContract({},{task});
    await c.compareOutcomes({task});await c.search({query:task});
    for(const call of calls.slice(-4))assert.equal(call.params.arguments.task??call.params.arguments.query,task);
  }
});
test('2001 characters are rejected before transport with the actual bound',()=>{
  const c=new LoopdoseClient({fetchImpl:()=>{throw new Error('transport must not run');}});
  for(const task of ['x'.repeat(2001),'😀'.repeat(2001)])
    for(const action of [()=>validateContract({...base,task}),()=>c.chooseTool({task}),
      ()=>c.checkContract({},{task}),()=>c.compareOutcomes({task}),()=>c.search({query:task})])
      assert.throws(action,/2000.*2001/);
});
test('existing short contract and evaluation fingerprints do not change',()=>{
  assert.equal(contractFingerprint(base),v.legacy.contract_fingerprint);
  assert.equal(evaluationFingerprint(base),v.legacy.evaluation_fingerprint);
});
