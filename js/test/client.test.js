import test from 'node:test';
import assert from 'node:assert/strict';
import {LoopdoseClient,LoopdoseError} from '../index.js';
const fixture=(request,result)=>new Response(JSON.stringify({jsonrpc:'2.0',id:JSON.parse(request.body).id,result}),{headers:{'content-type':'application/json'}});
test('functional search and compare, no tracking, local fixture',async()=>{
 const calls=[];const c=new LoopdoseClient({fetchImpl:async(url,request)=>{calls.push({url,request});return fixture(request,{content:[{type:'text',text:'{"results":[{"id":"local-only","category":"documents"}]}'}]});}});
 assert.equal((await c.search({category:'documents',query:'OCR'})).results[0].id,'local-only');
 await c.compare(['a','b']);
 const req=calls[0].request;
 assert.equal(req.method,'POST');assert.equal(req.redirect,'error');assert.equal(JSON.parse(req.body).params.arguments.category,'documents');
 assert.equal(req.headers['x-loopdose-analytics-id'],undefined);assert.equal(req.headers.authorization,undefined);
 assert.equal(JSON.parse(calls[1].request.body).params.name,'compare_capabilities');
});
test('input and tool error',async()=>{
 const c=new LoopdoseClient({fetchImpl:async(_,r)=>fixture(r,{isError:true})});
 assert.throws(()=>c.compare(['a','a']),TypeError);assert.throws(()=>c.search({limit:0}),TypeError);
 assert.throws(()=>new LoopdoseClient({endpoint:'http://example.org/mcp'}),TypeError);
 await assert.rejects(c.search(),LoopdoseError);
});
test('initialization and tools listing',async()=>{
 const c=new LoopdoseClient({fetchImpl:async(_,r)=>fixture(r,{method:JSON.parse(r.body).method})});
 assert.equal((await c.initialize()).method,'initialize');assert.equal((await c.listTools()).method,'tools/list');
});
import {verifyRun,normNumber,normDate,normId,normText,validateContract} from '../index.js';
import {readFileSync} from 'node:fs';
test('local verifier matches the shared vectors',()=>{
 const v=JSON.parse(readFileSync(new URL('../../verify-vectors.json',import.meta.url),'utf8'));
 for(const [x,y] of v.number)assert.equal(normNumber(x),y,String(x));
 for(const [x,y] of v.date)assert.equal(normDate(x),y,String(x));
 for(const [x,y] of v.id)assert.equal(normId(x),y,String(x));
 for(const [x,y] of v.text)assert.equal(normText(x),y,String(x));
 assert.deepEqual(verifyRun(v.run.contract,v.run.items),v.run.expected);
 assert.throws(()=>validateContract({task:'x'}));
});
test('quote calls send the identity token only for write tools',async()=>{
 const calls=[];const token='a'.repeat(43);
 const c=new LoopdoseClient({identityToken:token,fetchImpl:async(url,request)=>{calls.push(request);return fixture(request,{content:[{type:'text',text:'{"ok":true}'}]});}});
 await c.getQuotes('r1');await c.requestQuote({task:'Extract invoice totals',unit:'invoice',acceptance:{verifier:'field_match',fields:[{name:'total',type:'number'}]}});
 await c.compareOutcomes({task:'invoice'});
 assert.equal(calls[0].headers.authorization,undefined);
 assert.equal(calls[1].headers.authorization,'Bearer '+token);
 assert.equal(calls[2].headers.authorization,undefined);
 assert.equal(JSON.parse(calls[1].body).params.name,'request_quote');
 assert.throws(()=>new LoopdoseClient().requestQuote({}));  // invalid contract; no account is needed
 assert.throws(()=>new LoopdoseClient({identityToken:'short'}),TypeError);
});
test('submitReceipt needs no account and goes through the MCP tool',async()=>{
 const calls=[];
 const c=new LoopdoseClient({fetchImpl:async(url,r)=>{calls.push({url,r});return fixture(r,{content:[{type:'text',text:'{"id":"x","status":"pending","public":false}'}]});}});
 await assert.rejects(async()=>c.submitReceipt({a:1}),TypeError);
 const out=await c.submitReceipt({schema_version:'0.1'},{consent:true,decisionId:'d-1'});
 assert.equal(out.status,'pending');assert.equal(calls[0].url,'https://loopdose.com/mcp');
 assert.deepEqual(JSON.parse(calls[0].r.body).params,{name:'submit_outcome_receipt',arguments:{consent:true,receipt:{schema_version:'0.1'},decision_id:'d-1'}});
 assert.equal(calls[0].r.headers.authorization,undefined);
});
const TOOLS={choose_tool:'chooseTool',check_contract:'checkContract',get_capability:'getCapability',search_capabilities:'search',compare_outcomes:'compareOutcomes',verify_run:'verifyRemote',submit_outcome_receipt:'submitReceipt',request_quote:'requestQuote',get_quotes:'getQuotes',cancel_request:'cancelRequest',list_requests:'listRequests',submit_quote:'submitQuote',register_identity:'registerIdentity'};
test('every public MCP tool has a client method',()=>{
 const c=new LoopdoseClient();for(const m of Object.values(TOOLS))assert.equal(typeof c[m],'function',m);
});
test('decision cycle and quote requests need no account',async()=>{
 const calls=[];const c=new LoopdoseClient({fetchImpl:async(_,r)=>{calls.push(r);return fixture(r,{content:[{type:'text',text:'{"ok":true}'}]});}});
 const p=()=>JSON.parse(calls.at(-1).body).params;
 await c.chooseTool({task:'extract invoice totals',volume:1000,max_cost_per_result:0.01,currency:'GBP',min_acceptance_rate:0.95,other_cost_per_result:0.002});
 assert.deepEqual(p(),{name:'choose_tool',arguments:{task:'extract invoice totals',volume:1000,max_cost_per_result:0.01,min_acceptance_rate:0.95,other_cost_per_result:0.002,currency:'GBP'}});
 await c.checkContract({as_of:'2026-12-26',options:[]},{task:'extract invoice totals'});assert.equal(p().arguments.snapshot.as_of,'2026-12-26');
 await c.getCapability('mistral-ocr');assert.deepEqual(p(),{name:'get_capability',arguments:{id:'mistral-ocr'}});
 await c.listRequests({capabilityId:'mistral-ocr'});assert.deepEqual(p().arguments,{capability_id:'mistral-ocr'});
 await c.search({query:'ocr',provider:'mistral'});assert.equal(p().arguments.provider,'mistral');
 await c.requestQuote({task:'Extract invoice totals',unit:'invoice',acceptance:{verifier:'field_match',fields:[{name:'total',type:'number'}]}});assert.equal(p().name,'request_quote');
 await c.cancelRequest('r1',{cancelKey:'k1'});assert.deepEqual(p(),{name:'cancel_request',arguments:{request_id:'r1',cancel_key:'k1'}});
 assert.ok(calls.every(r=>r.headers.authorization===undefined));
 assert.throws(()=>c.chooseTool({}),TypeError);assert.throws(()=>c.chooseTool({task:'x',volume:-1}),TypeError);
 assert.throws(()=>c.checkContract(null,{task:'x'}),TypeError);assert.throws(()=>c.cancelRequest('r1'),TypeError);
 assert.throws(()=>c.registerIdentity({name:'Acme OCR',actorType:'agent'}),TypeError);
 await c.registerIdentity({name:'Acme OCR',actorType:'agent',consent:true});assert.deepEqual(p(),{name:'register_identity',arguments:{name:'Acme OCR',actorType:'agent',consent:true}});
});

// The published package reported 0.3.0 as 0.4.0 went out: VERSION must follow package.json.
test('VERSION matches package.json', async () => {
  const { readFileSync } = await import('node:fs');
  const { VERSION } = await import('../index.js');
  assert.equal(VERSION, JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version);
});
