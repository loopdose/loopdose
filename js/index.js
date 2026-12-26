export {validateContract,taskContractSchema,CONTRACT_VERSION} from './contract.js';
export {verifyRun,costPerAccepted,normNumber,normDate,normId,normText} from './verify.js';
export {buildReceipt,contractFingerprint,outcomeReceiptSchema,RECEIPT_VERSION} from './receipt.js';
export const VERSION='0.2.1';
const DEFAULT = 'https://loopdose.com/mcp';
export class LoopdoseError extends Error {
  constructor(message) { super(message); this.name = 'LoopdoseError'; }
}
export class LoopdoseClient {
  constructor({endpoint=DEFAULT,timeoutMs=10000,fetchImpl=globalThis.fetch,userAgent='Loopdose-MCP-SDK/0.2.1',identityToken=null} = {}) {
    const url=new URL(endpoint);
    if(url.username||url.password||url.search||url.hash||!(url.protocol==='https:'||(url.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(url.hostname))))throw new TypeError('Use an HTTPS MCP endpoint or local HTTP endpoint');
    if(!Number.isInteger(timeoutMs)||timeoutMs<100||timeoutMs>120000)throw new TypeError('Invalid timeout');
    if(identityToken!==null&&!(typeof identityToken==='string'&&/^[A-Za-z0-9_-]{43}$/.test(identityToken)))throw new TypeError('Invalid identity token');
    this.endpoint=url.href;this.timeoutMs=timeoutMs;this.fetchImpl=fetchImpl;this.userAgent=userAgent;this.id=0;this.#token=identityToken;
  }
  #token;
  async #rpc(method,params={},auth=false) {
    const id=++this.id;
    const r=await this.fetchImpl(this.endpoint,{method:'POST',redirect:'error',headers:{'content-type':'application/json',accept:'application/json, text/event-stream','user-agent':this.userAgent,...(auth&&this.#token?{authorization:'Bearer '+this.#token}:{})},body:JSON.stringify({jsonrpc:'2.0',id,method,params}),signal:AbortSignal.timeout(this.timeoutMs)});
    if(!r.ok)throw new LoopdoseError('HTTP '+r.status);
    let response;
    try{const type=r.headers.get('content-type')||'';const raw=await r.text();if(type.includes('text/event-stream')){for(const event of raw.split(/\r?\n\r?\n/)){const data=event.split(/\r?\n/).filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trimStart()).join('\n');if(data){const v=JSON.parse(data);if(v.id===id){response=v;break;}}}}else response=JSON.parse(raw);}catch{throw new LoopdoseError('Invalid MCP response');}
    if(response?.jsonrpc!=='2.0'||response.id!==id||response.error||!Object.hasOwn(response,'result'))throw new LoopdoseError('MCP request rejected or invalid');
    return response.result;
  }
  initialize() { return this.#rpc('initialize',{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'loopdose',version:VERSION}}); }
  listTools() { return this.#rpc('tools/list'); }
  async #call(name,args,auth=false) {
    const r=await this.#rpc('tools/call',{name,arguments:args},auth);
    if(r?.isError||r?.content?.[0]?.type!=='text')throw new LoopdoseError('Tool rejected or invalid');
    try{return JSON.parse(r.content[0].text);}catch{throw new LoopdoseError('Invalid tool response');}
  }
  search({query='',category='',access='',limit=20,offset=0} = {}) {
    if(typeof query!=='string'||query.length>200||typeof category!=='string'||category.length>30||typeof access!=='string'||access.length>30||!Number.isInteger(limit)||limit<1||limit>100||!Number.isInteger(offset)||offset<0||offset>10000)throw new TypeError('Invalid search options');
    return this.#call('search_capabilities',{query,category,access,limit,offset});
  }
  compare(ids) {
    if(!Array.isArray(ids)||ids.length<2||ids.length>4||new Set(ids).size!==ids.length||ids.some(x=>typeof x!=='string'||!x||x.length>100))throw new TypeError('Choose 2–4 distinct IDs');
    return this.#call('compare_capabilities',{ids});
  }
  // Measured comparisons published by Loopdose. Returns none rather than estimates.
  compareOutcomes(args={}) {
    if(!args||typeof args!=='object'||Array.isArray(args))throw new TypeError('Invalid arguments');
    return this.#call('compare_outcomes',args);
  }
  // Remote, stateless check. To keep documents on your machine use the
  // exported verifyRun(contract, items) instead: same rules, no network.
  verifyRemote(contract,items) { return this.#call('verify_run',{contract,items}); }
  requestQuote(contract,{expiresInDays}={}) {
    if(!this.#token)throw new TypeError('requestQuote needs identityToken');
    return this.#call('request_quote',{contract,...(expiresInDays?{expires_in_days:expiresInDays}:{})},true);
  }
  submitQuote(quote) {
    if(!this.#token)throw new TypeError('submitQuote needs identityToken');
    return this.#call('submit_quote',quote,true);
  }
  // Private, consented self-report of a real run. Sends only the minimized
  // Outcome Receipt (never documents, outputs or the contract text).
  async submitReceipt(receipt,{consent=false}={}) {
    if(!this.#token)throw new TypeError('submitReceipt needs identityToken');
    if(consent!==true)throw new TypeError('submitReceipt needs consent: true');
    if(!receipt||typeof receipt!=='object'||Array.isArray(receipt))throw new TypeError('Invalid receipt');
    const r=await this.fetchImpl(new URL('/api/evidence',this.endpoint).href,{method:'POST',redirect:'error',headers:{'content-type':'application/json',accept:'application/json','user-agent':this.userAgent,authorization:'Bearer '+this.#token},body:JSON.stringify({consent:true,receipt}),signal:AbortSignal.timeout(this.timeoutMs)});
    let body;try{body=await r.json();}catch{throw new LoopdoseError('Invalid response');}
    if(r.status!==202)throw new LoopdoseError('HTTP '+r.status+(body?.error?': '+String(body.error).slice(0,200):''));
    return body;
  }
  getQuotes(requestId) {
    if(typeof requestId!=='string'||!requestId||requestId.length>80)throw new TypeError('Invalid request id');
    return this.#call('get_quotes',{request_id:requestId});
  }
}
