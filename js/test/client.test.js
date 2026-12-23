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
 assert.throws(()=>new LoopdoseClient().requestQuote({}),TypeError);
 assert.throws(()=>new LoopdoseClient({identityToken:'short'}),TypeError);
});
test('submitReceipt sends only the receipt, with consent and token',async()=>{
 const calls=[];const token='a'.repeat(43);
 const c=new LoopdoseClient({identityToken:token,fetchImpl:async(url,r)=>{calls.push({url,r});return new Response(JSON.stringify({id:'x',status:'pending',provenance:'self_reported',public:false}),{status:202,headers:{'content-type':'application/json'}});}});
 await assert.rejects(c.submitReceipt({a:1}),TypeError);
 const out=await c.submitReceipt({schema_version:'0.1'},{consent:true});
 assert.equal(out.status,'pending');assert.equal(calls[0].url,'https://loopdose.com/api/evidence');
 assert.deepEqual(JSON.parse(calls[0].r.body),{consent:true,receipt:{schema_version:'0.1'}});
 assert.equal(calls[0].r.headers.authorization,'Bearer '+token);
 await assert.rejects(new LoopdoseClient().submitReceipt({},{consent:true}),TypeError);
});
